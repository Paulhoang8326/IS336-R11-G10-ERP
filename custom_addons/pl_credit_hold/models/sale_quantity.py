from odoo import _, api, models
from odoo.exceptions import UserError, ValidationError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def action_confirm(self):
        # Đơn số âm làm giảm công nợ dự kiến của khách và sinh phiếu giao ngược: chặn trước khi xét công nợ.
        for order in self.filtered(lambda o: o.state in ("draft", "sent")):
            bad = order.order_line.filtered(
                lambda line: not line.display_type and not line.is_downpayment and line.product_uom_qty <= 0
            )
            if bad:
                raise UserError(
                    _(
                        "%(order)s cannot be confirmed, the quantity must be greater than 0: %(products)s",
                        order=order.name,
                        products=", ".join(line.product_id.display_name or line.name for line in bad),
                    )
                )
        return super().action_confirm()


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    @api.constrains("product_uom_qty")
    def _pl_check_product_uom_qty(self):
        for line in self:
            if not line.display_type and line.product_uom_qty < 0:
                raise ValidationError(
                    _(
                        "The quantity of %s cannot be negative. To take goods back, use Return on the delivery.",
                        line.product_id.display_name or line.name,
                    )
                )
