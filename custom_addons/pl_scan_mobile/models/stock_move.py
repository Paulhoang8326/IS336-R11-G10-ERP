from odoo import api, models

from .stock_picking import PICKED_STATES


class StockMove(models.Model):
    _inherit = "stock.move"

    def _action_assign(self, force_qty=False):
        # Phiếu đã soạn: hàng mới về không được tự giữ thêm vào, vì số lượng trên phiếu là số đã lấy ra khỏi kệ.
        return super(
            StockMove, self.filtered(lambda m: m.picking_id.pl_pick_state not in PICKED_STATES)
        )._action_assign(force_qty=force_qty)

    def _pl_check_inventory_rights(self):
        """Chặn cả đường vòng: tạo phiếu tới địa điểm kiểm kê. Hàng hủy (scrap) vẫn theo quyền kho chuẩn."""
        if any(
            m.is_inventory
            or any(loc.usage == "inventory" and not loc.scrap_location for loc in m.location_id | m.location_dest_id)
            for m in self
        ):
            self.env["stock.quant"]._pl_check_apply_rights()

    @api.model_create_multi
    def create(self, vals_list):
        moves = super().create(vals_list)
        moves.filtered(lambda m: m.state == "done")._pl_check_inventory_rights()
        return moves

    def write(self, vals):
        if vals.get("state") == "done":
            self._pl_check_inventory_rights()
        res = super().write(vals)
        if "product_uom_qty" in vals or vals.get("picking_id"):
            # Đơn bán tăng số lượng hoặc thêm dòng sau khi soạn xong: phiếu lại thành thiếu, hiện lại trên /scan.
            for picking in self.picking_id.filtered(lambda p: p.pl_pick_state == "picked" and p.state != "done"):
                if not picking._pl_is_fully_picked():
                    picking.pl_pick_state = "short"
        return res


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    def _pl_sync_picked(self):
        """Phiếu đã soạn: Odoo giao theo qty_picked (OCA stock_move_line_qty_picked), còn điều phối sửa Quantity.

        Không đồng bộ thì sửa Quantity từ 10 xuống 8 vẫn giao 10.
        """
        if self.env.context.get("move_line_pick_qty"):
            return
        for ml in self:
            if ml.picking_id.pl_pick_state in PICKED_STATES and ml.state not in ("done", "cancel"):
                if ml.qty_picked != ml.quantity:
                    ml.qty_picked = ml.quantity

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._pl_sync_picked()
        return lines

    def write(self, vals):
        res = super().write(vals)
        if "quantity" in vals and "qty_picked" not in vals:
            self._pl_sync_picked()
        return res
