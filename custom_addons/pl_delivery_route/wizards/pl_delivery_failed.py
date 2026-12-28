from datetime import timedelta

from odoo import _, fields, models
from odoo.exceptions import UserError

from ..models.stock_picking import FAIL_REASONS


class PlDeliveryFailed(models.TransientModel):
    _name = "pl.delivery.failed"
    _description = "Failed Delivery"

    picking_ids = fields.Many2many(
        "stock.picking", string="Transfers", required=True, default=lambda self: self.env.context.get("active_ids")
    )
    reason = fields.Selection(FAIL_REASONS, "Reason", required=True)
    new_date = fields.Date(
        "New Delivery Date", required=True, default=lambda self: fields.Date.context_today(self) + timedelta(days=1)
    )
    note = fields.Char("Note")

    def action_apply(self):
        self.ensure_one()
        # Cùng người được Validate phiếu giao khách (models/stock_move.py), báo trước khi ghi gì.
        self.picking_ids.move_ids._pl_check_delivery_done_rights()
        if self.new_date < fields.Date.context_today(self):
            raise UserError(_("The new delivery date cannot be in the past."))
        self.picking_ids._pl_delivery_failed(self.reason, self.new_date, self.note)
        return {"type": "ir.actions.act_window_close"}
