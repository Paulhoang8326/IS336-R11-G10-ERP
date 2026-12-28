from odoo import _, api, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    def button_confirm(self):
        # Đơn số âm có tổng tiền âm, luôn dưới ngưỡng duyệt: không chặn thì qua mặt bước duyệt của Giám đốc.
        for order in self.filtered(lambda o: o.state in ("draft", "sent")):
            bad = order.order_line.filtered(
                lambda l: not l.display_type and float_compare(l.product_qty, 0, precision_rounding=l.product_uom.rounding) <= 0
            )
            if bad:
                raise UserError(
                    _(
                        "%(order)s cannot be confirmed, the quantity must be greater than 0: %(products)s",
                        order=order.name,
                        products=", ".join(bad.mapped("product_id.display_name")),
                    )
                )
        return super().button_confirm()


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    _PL_APPROVED_FIELDS = {"product_qty", "product_uom_qty", "product_uom", "product_id", "price_unit", "discount",
                           "taxes_id", "order_id", "product_packaging_qty", "product_packaging_id"}

    @api.constrains("product_qty")
    def _pl_check_product_qty(self):
        for line in self:
            if not line.display_type and line.product_qty < 0:
                raise ValidationError(
                    _(
                        "The quantity of %s cannot be negative. To send goods back to the vendor, use Return on the receipt.",
                        line.product_id.display_name,
                    )
                )

    # ------------------------------------------------------------------ sửa đơn đã duyệt

    def _pl_approved_terms(self):
        """{dòng: (số lượng, đơn giá sau chiết khấu, thuế, thành tiền)} của các dòng thuộc đơn đã duyệt, theo đơn vị
        gốc của sản phẩm để đổi đơn vị trên dòng cũng so được."""
        terms = {}
        for line in self.filtered(lambda l: l.order_id.state in ("purchase", "done") and not l.display_type):
            price = line.price_unit * (1 - (line.discount or 0.0) / 100)
            if line.product_uom and line.product_id:
                price = line.product_uom._compute_price(price, line.product_id.uom_id)
            terms[line] = (line.product_id, line.product_uom_qty, price, line.taxes_id, line.price_total)
        return terms

    def _pl_check_no_increase(self, before):
        """Đơn đã duyệt chỉ người có quyền duyệt mới được sửa tăng; không thì bước duyệt của Giám đốc mất tác dụng.

        Giảm số lượng, giảm giá, đổi ngày, ghi chú vẫn sửa được. Dòng thêm vào coi như tăng từ 0. Code phía server chạy
        bằng sudo() được bỏ qua.
        """
        if self.env.su:
            return
        prec = self.env["decimal.precision"].precision_get("Product Price")
        for line, (product, qty, price, taxes, total) in self._pl_approved_terms().items():
            old_product, old_qty, old_price, old_taxes, old_total = before.get(
                line, (product, 0.0, price, taxes, total)
            )
            increased = (
                float_compare(qty, old_qty, precision_rounding=line.product_id.uom_id.rounding or 0.01) > 0
                or float_compare(price, old_price, precision_digits=prec) > 0
                or (product != old_product and qty)
                or (taxes != old_taxes and line.order_id.currency_id.compare_amounts(total, old_total) > 0)
            )
            if increased and not line.order_id._approval_allowed():
                raise UserError(
                    _(
                        "%(order)s is already approved: the quantity or price of %(product)s cannot be increased and "
                        "no product can be added. Create a new purchase order for the additional goods, or ask the "
                        "director to change this one.",
                        order=line.order_id.name,
                        product=line.product_id.display_name or line.name,
                    )
                )

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._pl_check_no_increase({})
        return lines

    def write(self, vals):
        if self.env.su or not self._PL_APPROVED_FIELDS & set(vals):
            return super().write(vals)
        before = self._pl_approved_terms()
        res = super().write(vals)
        self._pl_check_no_increase(before)
        return res
