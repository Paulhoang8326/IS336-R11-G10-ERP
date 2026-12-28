{
    "name": "Phan Lam FEFO Pick",
    "summary": "Giữ hàng cho đơn bán chỉ từ các lô còn đủ hạn dùng tối thiểu của khách, vẫn FEFO; hỏi lại khi xác nhận đơn bán thiếu hàng",
    "version": "18.0.1.1.0",
    "category": "Inventory/Inventory",
    "depends": ["sale_stock", "product_expiry"],
    "license": "LGPL-3",
    "data": [
        "security/ir.model.access.csv",
        "views/res_partner_views.xml",
        "views/sale_order_views.xml",
        "views/sale_shortage_views.xml",
        "views/stock_picking_views.xml",
        "views/stock_lot_views.xml",
    ],
    "installable": True,
    "application": False,
}
