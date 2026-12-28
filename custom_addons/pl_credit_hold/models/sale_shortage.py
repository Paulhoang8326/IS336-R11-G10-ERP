from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def action_pl_credit_approve_ask(self):
        """Nút Approve Credit trên form: duyệt là xác nhận luôn, nên thiếu hàng thì hỏi lại trước khi duyệt."""
        self._pl_check_manager_pending()
        return self._pl_ask_shortage({"pl_credit_approve": True}) or self.action_pl_credit_approve()


class SaleShortageConfirm(models.TransientModel):
    _inherit = "pl.sale.shortage.confirm"

    def _pl_confirm_order(self):
        if self.env.context.get("pl_credit_approve"):
            return self.order_id.action_pl_credit_approve()
        return super()._pl_confirm_order()
