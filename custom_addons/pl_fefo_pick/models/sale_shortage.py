from datetime import timedelta

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.tools import float_compare, formatLang

from ..services import shelf_life


class SaleOrder(models.Model):
    _inherit = "sale.order"

    # Không lưu và chỉ đặt trên form: danh sách đơn không đọc trường này nên không phải xét tồn từng đơn.
    pl_shortage_html = fields.Html("Not Enough Stock", compute="_compute_pl_shortage_html", sanitize=False)

    @api.depends("state", "commitment_date", "partner_id", "order_line.product_id", "order_line.product_uom_qty",
                 "order_line.product_uom", "order_line.warehouse_id", "order_line.customer_lead")
    def _compute_pl_shortage_html(self):
        for order in self:
            rows = order._pl_expected_shortages() if order.state in ("draft", "sent") else []
            order.pl_shortage_html = order._pl_shortage_table(rows) if rows else False

    def _pl_expected_shortages(self):
        """Hàng sẽ thiếu nếu xác nhận báo giá ngay bây giờ: [(sản phẩm, số đặt, số giao được)], theo đơn vị sản phẩm.

        Hỏi stock.quant với đúng context mà stock.move dùng khi giữ hàng (`with_expiration` của product_expiry,
        `pl_min_expiration_date` của module này), nên trừ phần đơn khác đã giữ và lô không đủ hạn cho khách.
        """
        self.ensure_one()
        order = self.sudo()
        needs = {}
        for line in order.order_line:
            # Trên form đang sửa, line là bản ghi tạm; _origin là sản phẩm và kho thật trong database.
            product = line.product_id._origin
            if line.display_type or not product.is_storable or line.product_uom_qty <= 0:
                continue
            need = needs.setdefault((product, line.warehouse_id._origin), {"qty": 0.0, "line": line})
            need["qty"] += line.product_uom._compute_quantity(
                line.product_uom_qty, product.uom_id, rounding_method="HALF-UP")
        rows = []
        for (product, warehouse), need in needs.items():
            # Ngày của move như sale.order.line._prepare_procurement_values.
            date = order.commitment_date or need["line"]._expected_date()
            date -= timedelta(days=order.company_id.security_lead)
            quants = order.env["stock.quant"]
            if product.use_expiration_date:
                pct = order.partner_id.commercial_partner_id.pl_min_shelf_life_pct
                quants = quants.with_context(
                    with_expiration=date,
                    pl_min_expiration_date=shelf_life.min_expiration_date(date, pct, product.expiration_time),
                )
            available = quants._get_available_quantity(product, warehouse.lot_stock_id)
            if float_compare(available, need["qty"], precision_rounding=product.uom_id.rounding) < 0:
                rows.append((product, need["qty"], available))
        return rows

    def _pl_reservation_shortages(self):
        """Hàng thiếu thật sau khi xác nhận, đọc từ số lượng các move xuất kho vừa giữ được. Cùng dạng trên."""
        self.ensure_one()
        needs = {}
        for move in self.sudo().picking_ids.move_ids:
            # Chỉ xét bước lấy hàng khỏi kho; loại phiếu không giữ hàng lúc xác nhận thì chưa biết thiếu hay đủ.
            if (move.state in ("done", "cancel") or move.move_orig_ids or move._should_bypass_reservation()
                    or not move._should_assign_at_confirm()):
                continue
            need = needs.setdefault(move.product_id, [0.0, 0.0])
            need[0] += move.product_qty
            need[1] += move.product_uom._compute_quantity(
                move.quantity, move.product_id.uom_id, rounding_method="HALF-UP")
        return [
            (product, ordered, reserved) for product, (ordered, reserved) in needs.items()
            if float_compare(reserved, ordered, precision_rounding=product.uom_id.rounding) < 0
        ]

    def _pl_shortage_table(self, rows):
        def fmt(qty, product):
            whole = float_compare(qty, round(qty), precision_digits=3) == 0
            return "%s %s" % (formatLang(self.env, qty, digits=0 if whole else 2), product.uom_id.name)

        cell = Markup('<td class="text-end">%s</td>')
        body = Markup("").join(
            Markup("<tr><td>%s</td>%s%s%s</tr>") % (
                product.display_name,
                cell % fmt(ordered, product),
                cell % fmt(available, product),
                cell % fmt(ordered - available, product),
            )
            for product, ordered, available in rows
        )
        head = Markup('<th>%s</th><th class="text-end">%s</th><th class="text-end">%s</th><th class="text-end">%s</th>') % (
            _("Product"), _("Ordered"), _("Can Deliver"), _("Short"))
        return Markup('<table class="table table-sm mb-0"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>') % (
            head, body)

    def _pl_ask_shortage(self, context=None):
        """Hộp hỏi lại khi báo giá có hàng thiếu, False khi đủ hàng."""
        self.ensure_one()
        if self.state not in ("draft", "sent") or not self._pl_expected_shortages():
            return False
        # Tạo sẵn bản ghi thay vì truyền default_order_id: context đó sẽ lọt vào action_confirm.
        wizard = self.env["pl.sale.shortage.confirm"].create({"order_id": self.id})
        return {
            "type": "ir.actions.act_window",
            "name": _("Not Enough Stock"),
            "res_model": wizard._name,
            "res_id": wizard.id,
            "view_mode": "form",
            "views": [(False, "form")],
            "target": "new",
            "context": context or {},
        }

    def action_pl_confirm(self):
        """Nút Confirm trên form: thiếu hàng thì hỏi lại. Gọi action_confirm qua API vẫn xác nhận ngay."""
        return self._pl_ask_shortage({"validate_analytic": True}) or self.action_confirm()

    def _action_confirm(self):
        # Chỉ chạy cho đơn thật sự được xác nhận: đơn bị pl_credit_hold giữ lại không tới đây.
        res = super()._action_confirm()
        for order in self:
            rows = order._pl_reservation_shortages()
            if rows:
                order.message_post(
                    body=Markup("<p>%s</p>%s") % (
                        _("Order confirmed without enough stock. The short quantity waits for new stock:"),
                        order._pl_shortage_table(rows),
                    ),
                    subtype_xmlid="mail.mt_note",
                )
        return res
