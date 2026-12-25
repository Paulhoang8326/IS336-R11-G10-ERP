{
    "name": "Phan Lam Scan Mobile",
    "summary": "Trang quét kho cho điện thoại tại /scan: nhận hàng có ô gợi ý và hạn dùng, soạn hàng xuất, kiểm kê bằng camera",
    "version": "18.0.1.2.0",
    "category": "Inventory/Inventory",
    "depends": ["stock_barcodes", "sale_stock", "purchase_stock"],
    "license": "LGPL-3",
    "data": [
        "security/security.xml",
        "views/templates.xml",
        "views/stock_picking_views.xml",
        "views/stock_quant_views.xml",
    ],
    "installable": True,
    "application": False,
}
