from odoo import _, fields, models
from odoo.exceptions import UserError
from odoo.tools import format_date

MUI_GIO_MAC_DINH = "Asia/Ho_Chi_Minh"
FAIL_REASONS = [
    ("absent", "Customer absent"),
    ("refused", "Customer refused the goods"),
    ("address", "Wrong address or phone number"),
    ("vehicle", "Vehicle or road problem"),
    ("other", "Other"),
]


class StockPicking(models.Model):
    _inherit = "stock.picking"

    pl_trip_id = fields.Many2one("pl.delivery.trip", "Delivery Trip", readonly=True, copy=False, index=True)
    pl_stop_sequence = fields.Integer("Stop Sequence", readonly=True, copy=False)
    pl_failed_date = fields.Date("Last Failed Delivery", readonly=True, copy=False)
    pl_failed_reason = fields.Selection(FAIL_REASONS, "Failure Reason", readonly=True, copy=False)

    def _pl_delivery_failed(self, reason, new_date, note=False):
        """Xe đã đi nhưng khách không nhận gì: gỡ phiếu khỏi chuyến và Batch Transfer, dời ngày giao.

        Phiếu vẫn Ready, vẫn giữ hàng và lô đã soạn (tồn chưa trừ vì chưa Validate), nên kế hoạch của ngày mới lấy lại
        được. Chuyến cũ vẫn giữ phiếu trong danh sách điểm giao để biết hôm đó xe đã chở gì.
        """
        labels = dict(self._fields["pl_failed_reason"]._description_selection(self.env))
        for picking in self:
            if picking.state in ("done", "cancel") or not picking.pl_trip_id:
                raise UserError(_("%s is not out for delivery: it is closed or not on a confirmed trip.", picking.name))
            trip, batch, old = picking.pl_trip_id, picking.batch_id, picking.scheduled_date
            picking.write(
                {
                    "pl_trip_id": False,
                    "pl_stop_sequence": 0,
                    "batch_id": False,
                    "batch_sequence": 0,
                    "pl_failed_date": trip.date,
                    "pl_failed_reason": reason,
                    # Giữ giờ giao, chỉ đổi ngày. Việt Nam không đổi giờ mùa nên cộng số ngày là đủ.
                    "scheduled_date": old + (new_date - fields.Datetime.context_timestamp(
                        self.with_context(tz=self.env.user.tz or MUI_GIO_MAC_DINH), old).date()),
                }
            )
            if batch and not batch.picking_ids:
                batch.state = "cancel"
            body = _(
                "Delivery failed on trip %(trip)s: %(reason)s. New delivery date: %(date)s.",
                trip=trip.display_name,
                reason=labels[reason],
                date=format_date(self.env, new_date),
            )
            picking.message_post(body=f"{body} {note}" if note else body)

    def _pl_weight_kg(self):
        """Tải của từng phiếu (kg): tổng số lượng × cân nặng sản phẩm của các move.

        move.product_qty là số lượng đã quy về đơn vị tính của sản phẩm (dòng bán theo thùng vẫn lưu số
        đơn vị lẻ), còn product.weight là cân nặng một đơn vị tính đó. Cân nặng đổi về kg nếu database
        dùng pound.
        """
        uom_can = self.env["product.template"]._get_weight_uom_id_from_ir_config_parameter()
        kg = self.env.ref("uom.product_uom_kgm")
        ket_qua = {}
        for picking in self:
            tong = sum(m.product_qty * m.product_id.weight for m in picking.move_ids if m.state != "cancel")
            ket_qua[picking.id] = uom_can._compute_quantity(tong, kg, round=False) if uom_can != kg else tong
        return ket_qua

    def button_validate(self):
        # Báo lỗi quyền ngay, trước khi hiện hộp thoại backorder.
        self.move_ids.filtered(lambda m: m.state not in ("done", "cancel"))._pl_check_delivery_done_rights()
        return super().button_validate()

    def write(self, vals):
        if vals.get("state") == "done":
            self.move_ids._pl_check_delivery_done_rights()
        return super().write(vals)
