from odoo import _, api, models
from odoo.exceptions import AccessError


class StockQuant(models.Model):
    _inherit = "stock.quant"

    @api.model
    def _pl_check_apply_rights(self):
        """Chênh lệch kiểm kê chỉ do quản lý kho áp; người đếm chỉ ghi số đếm. Code chạy bằng sudo() được bỏ qua."""
        if not self.env.su and not self.env.user.has_group("stock.group_stock_manager"):
            raise AccessError(
                _("Only an inventory manager can apply counted quantities. The count itself has been kept.")
            )

    def _apply_inventory(self):
        # Mọi đường áp chênh lệch (Apply, Apply All, hộp thoại lý do, sửa thẳng On Hand) đều qua đây.
        self._pl_check_apply_rights()
        return super()._apply_inventory()
