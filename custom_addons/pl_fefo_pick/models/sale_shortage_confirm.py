from odoo import fields, models


class SaleShortageConfirm(models.TransientModel):
    _name = "pl.sale.shortage.confirm"
    _description = "Confirm Order Without Enough Stock"

    order_id = fields.Many2one("sale.order", required=True, readonly=True, ondelete="cascade")
    shortage_html = fields.Html(related="order_id.pl_shortage_html", sanitize=False)

    def action_confirm_anyway(self):
        self.ensure_one()
        return self._pl_confirm_order()

    def _pl_confirm_order(self):
        return self.order_id.action_confirm()
