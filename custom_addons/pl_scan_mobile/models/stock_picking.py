from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

# Đã kết thúc soạn: số lượng trên phiếu là số hàng đang nằm ở khu chờ giao.
PICKED_STATES = ("short", "picked")


class StockPicking(models.Model):
    _inherit = "stock.picking"

    pl_pick_state = fields.Selection(
        [("picking", "Picking in Progress"), ("short", "Picked Short"), ("picked", "Picked")],
        "Picking Status",
        readonly=True,
        copy=False,
        index=True,
        help="Set by the /scan page on outgoing transfers. Picking does not change the stock: the stock and the "
        "delivered quantity only change when the transfer is validated.",
    )
    pl_pick_user_id = fields.Many2one("res.users", "Picked by", readonly=True, copy=False)
    pl_pick_date = fields.Datetime("Picked on", readonly=True, copy=False)

    @api.depends("pl_pick_state")
    def _compute_show_check_availability(self):
        # Phiếu đã soạn không giữ thêm hàng (models/stock_move.py): ẩn Check Availability để không bấm nhầm.
        super()._compute_show_check_availability()
        self.filtered(lambda p: p.pl_pick_state in PICKED_STATES).show_check_availability = False

    def _pl_is_fully_picked(self):
        """Mọi dòng đã lấy đủ số cần (đơn vị của dòng)."""
        self.ensure_one()
        moves = self.move_ids.filtered(lambda m: m.state not in ("done", "cancel"))
        return bool(moves) and all(
            float_compare(
                sum(ml.product_uom_id._compute_quantity(ml.qty_picked, m.product_uom) for ml in m.move_line_ids),
                m.product_uom_qty,
                precision_rounding=m.product_uom.rounding,
            )
            >= 0
            for m in moves
        )

    def _pl_finish_picking(self):
        """Kết thúc soạn, không Validate. Số lượng trên phiếu đặt bằng số thật đã lấy, phần không lấy được thôi giữ.

        Nhờ vậy điều phối mở phiếu thấy đúng số hàng trên xe, chỉ sửa xuống khi khách nhận ít hơn.
        """
        for picking in self:
            lines = picking.move_line_ids.filtered(lambda ml: ml.state not in ("done", "cancel"))
            if not any(ml.qty_picked for ml in lines):
                raise UserError(_("Nothing has been picked on %s yet.", picking.name))
            full = picking._pl_is_fully_picked()
            lines.filtered(lambda ml: not ml.qty_picked).unlink()
            for ml in lines.exists():
                if ml.quantity != ml.qty_picked:
                    ml.quantity = ml.qty_picked
            picking.write(
                {
                    "pl_pick_state": "picked" if full else "short",
                    "pl_pick_user_id": self.env.uid,
                    "pl_pick_date": fields.Datetime.now(),
                }
            )
            detail = "; ".join(
                f"{ml.product_id.display_name}, {ml.lot_id.name or '-'}, {ml.location_id.name}: "
                f"{ml.qty_picked:g} {ml.product_uom_id.name}"
                for ml in lines.exists()
            )
            title = _("Picked, waiting for delivery.") if full else _("Picked short, waiting for delivery.")
            picking.message_post(body=f"{title} {detail}")

    def _pl_reopen_picking(self):
        """Mở lại phiếu soạn thiếu để lấy tiếp: giữ phần đã lấy, giữ hàng lại cho phần còn thiếu."""
        self.filtered(lambda p: p.pl_pick_state == "short").pl_pick_state = "picking"
        self.move_ids.filtered(lambda m: m.state in ("confirmed", "waiting", "partially_available"))._action_assign()

    def action_pl_finish_picking(self):
        """Nút Finish Picking: chốt phiếu đang soạn dở ngay trên Odoo."""
        self._pl_finish_picking()

    def action_pl_restart_picking(self):
        """Nút Pick Again: bỏ số đã lấy, đưa phiếu về lại danh sách chờ soạn của /scan."""
        for picking in self:
            if picking.state in ("done", "cancel"):
                raise UserError(_("%s is already closed.", picking.name))
            picking.write({"pl_pick_state": False, "pl_pick_user_id": False, "pl_pick_date": False})
            picking.move_line_ids.write({"qty_picked": 0, "barcode_scan_state": "pending"})
            picking.move_ids.filtered(
                lambda m: m.state in ("confirmed", "waiting", "partially_available")
            )._action_assign()

    def button_validate(self):
        started = self.filtered(lambda p: p.pl_pick_state == "picking" and p.state != "done")
        if started:
            raise UserError(
                _(
                    "Picking is still in progress on %s. Finish it on /scan, or use Finish Picking, before validating.",
                    ", ".join(started.mapped("name")),
                )
            )
        return super().button_validate()
