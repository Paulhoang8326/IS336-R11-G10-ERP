{
    "name": "Phan Lam Purchase Replenish",
    "summary": "NV mua hàng (Purchase / User) xem gợi ý Replenishment, chỉnh số lượng và tạo RFQ từ quy tắc tồn Min/Max; chặn đơn mua số âm, sửa tăng đơn đã duyệt và nhận quá số đặt",
    "version": "18.0.1.1.0",
    "category": "Inventory/Purchase",
    "depends": ["purchase_stock"],
    "license": "LGPL-3",
    "data": [
        "security/ir.model.access.csv",
        "views/stock_orderpoint_menu.xml",
    ],
    "installable": True,
    "application": False,
}
