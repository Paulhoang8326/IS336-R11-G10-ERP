from odoo import _, api, models
from odoo.exceptions import UserError
from odoo.tools import float_compare


class StockMove(models.Model):
    _inherit = "stock.move"

    def _pl_check_over_receipt(self):
        """Không nhận quá số đã đặt: hóa đơn NCC lập theo số nhận, nhận dư là trả quá số Giám đốc đã duyệt.

        Kiểm sau khi phiếu đã Done nên dùng luôn Received Quantity của Odoo (đã tính các lần nhận trước, hàng trả
        NCC, đổi đơn vị). Báo lỗi thì cả giao dịch hoàn lại. Phiếu trả NCC không phải nhận hàng, bỏ qua.
        """
        moves = self.filtered(
            lambda m: m.state == "done" and m.purchase_line_id and not m.scrapped and not m._is_purchase_return()
        )
        over = [
            line
            for line in moves.sudo().purchase_line_id
            if float_compare(line.qty_received, line.product_qty, precision_rounding=line.product_uom.rounding) > 0
        ]
        if over:
            raise UserError(
                _(
                    "More goods received than ordered:\n%s\nReduce the received quantity. The surplus needs its own "
                    "purchase order.",
                    "\n".join(
                        _(
                            "- %(product)s (%(order)s): ordered %(ordered)g, received %(received)g %(uom)s",
                            product=line.product_id.display_name,
                            order=line.order_id.name,
                            ordered=line.product_qty,
                            received=line.qty_received,
                            uom=line.product_uom.name,
                        )
                        for line in over
                    ),
                )
            )

    def _action_done(self, cancel_backorder=False):
        moves = super()._action_done(cancel_backorder=cancel_backorder)
        moves._pl_check_over_receipt()
        return moves


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    # Phiếu nhập đã Done vẫn sửa được số lượng (nút Unlock, hoặc gọi API).
    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.move_id._pl_check_over_receipt()
        return lines

    def write(self, vals):
        res = super().write(vals)
        if "quantity" in vals:
            self.move_id._pl_check_over_receipt()
        return res
