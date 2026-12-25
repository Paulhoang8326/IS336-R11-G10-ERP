from odoo import _, api, models
from odoo.exceptions import AccessError


class StockMove(models.Model):
    _inherit = "stock.move"

    def _pl_check_delivery_done_rights(self):
        """Phiếu giao khách chỉ do điều phối (hoặc quản lý kho) hoàn tất, sau khi biết số khách thực nhận.

        Người soạn hàng (thủ kho, máy quét) không trừ tồn và không ghi đã giao được. Xét theo điểm đến là khách,
        không theo loại phiếu, nên đổi loại phiếu cũng không vòng qua được. Phiếu nhập, chuyển nội bộ, trả nhà
        cung cấp và hàng khách trả về không bị ảnh hưởng. Code phía server chạy bằng sudo() được bỏ qua.
        """
        if self.env.su or not any(m.location_dest_id.usage == "customer" for m in self):
            return
        user = self.env.user
        if not (
            user.has_group("pl_delivery_route.group_delivery_dispatcher") or user.has_group("stock.group_stock_manager")
        ):
            raise AccessError(
                _(
                    "Only a delivery dispatcher or an inventory manager can validate a customer delivery. "
                    "Warehouse staff pick the goods; the delivery is validated once the customer has received them."
                )
            )

    @api.model_create_multi
    def create(self, vals_list):
        moves = super().create(vals_list)
        moves.filtered(lambda m: m.state == "done")._pl_check_delivery_done_rights()
        return moves

    def write(self, vals):
        # _action_done (nút Validate, hộp thoại backorder, Batch Transfer) kết thúc bằng write state = done; gọi
        # write thẳng qua API cũng đi qua đây.
        if vals.get("state") == "done":
            self._pl_check_delivery_done_rights()
        return super().write(vals)


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    # Sửa một trong các trường này trên phiếu đã Done là đổi tồn kho và số đã giao.
    _PL_DONE_FIELDS = {"quantity", "lot_id", "location_id", "location_dest_id", "product_id"}

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.filtered(lambda ml: ml.move_id.state == "done").move_id._pl_check_delivery_done_rights()
        return lines

    def write(self, vals):
        if self._PL_DONE_FIELDS & set(vals):
            self.filtered(lambda ml: ml.move_id.state == "done").move_id._pl_check_delivery_done_rights()
        return super().write(vals)
