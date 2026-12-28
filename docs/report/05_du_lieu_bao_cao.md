# Dữ liệu và báo cáo

## 1. Dữ liệu chủ

Dùng cho: 1.6, 4.3. Tên trường là nhãn trên giao diện, trong ngoặc là tên kỹ thuật. Số lượng đọc từ `pl_moc` ngày 25/12/2026.

### Sản phẩm (150)

Menu: *Sales > Products > Products* hoặc *Inventory > Products > Products*. Model `product.template`.

| Trường | Ghi chú |
| --- | --- |
| Internal Reference (`default_code`) | Mã nội bộ, vd `NCC01-0054` |
| Name, Product Category (`name`, `categ_id`) | 22 nhóm hàng. Nhóm quyết định FEFO, FIFO và tài khoản kho |
| Barcode (`barcode`) | Mã nội bộ 13 số |
| Unit of Measure (`uom_id`) | Đều là *Units*. Thùng ghi ở *Packagings* (`packaging_ids`), 146 mã có |
| Sales Price, Cost (`list_price`, `standard_price`) | Giá bán thực lấy theo bảng giá của khách |
| Weight (`weight`) | Kg một đơn vị, dùng để tính tải xe |
| Tracking, Expiration Date (`tracking`, `use_expiration_date`, `expiration_time`) | Theo lô. Số ngày hạn dùng từ 270 đến 1.800 |
| Invoicing Policy, Control Policy (`invoice_policy`, `purchase_method`) | Theo số đã giao, theo số đã nhận |
| Vendors (`seller_ids`) | Nhà cung cấp, giá nhập, thời gian giao |

### Khách hàng (300)

Menu: *Sales > Orders > Customers*. Model `res.partner`.

| Trường | Ghi chú |
| --- | --- |
| Reference, Name, địa chỉ (`ref`, `name`, `street`, `city`) | Mã `KH0001`... |
| Tags (`category_id`) | Nhóm khách: tạp hóa 180, minimart 60, quán ăn 30, khách sạn 15, căn tin khu công nghiệp 15 |
| Pricelist (`property_product_pricelist`) | 5 bảng giá sỉ theo nhóm khách |
| Customer Payment Terms (`property_payment_term_id`) | Trả ngay 104, 7 ngày 106, 15 ngày 60, 30 ngày 30 |
| Partner Limit, Credit Limit (`use_partner_credit_limit`, `credit_limit`) | 196 khách có hạn mức. Khách trả ngay không đặt |
| Min. Shelf Life at Delivery (%) (`pl_min_shelf_life_pct`) | Trường nhóm thêm: 30, 50 hoặc 60 |
| Geo Latitude, Geo Longitude (`partner_latitude`, `partner_longitude`) | Dùng để lập tuyến, là tọa độ sinh ra |
| Salesperson (`user_id`) | `scripts/setup_sales.py` gán `nv_kinh_doanh` cho mọi khách chưa có |

### Nhà cung cấp (6)

Menu: *Purchase > Orders > Vendors*. Cùng model `res.partner`: mã `NCC01` đến `NCC06`, địa chỉ, *Vendor Payment Terms* (`property_supplier_payment_term_id`). Giá nhập và thời gian giao nằm ở thẻ *Purchase* của sản phẩm. Chưa có email.

### Vị trí kho (240 ô, 6 dãy)

Menu: *Inventory > Configuration > Warehouse Management > Locations*. Model `stock.location`: tên đầy đủ (`complete_name`, vd `PL/Stock/Dãy A - Wilmar/A-03-2`), mã vạch (`barcode`), loại (`usage`).

### Lô hàng (377)

Menu: *Inventory > Products > Lots / Serial Numbers*. Model `stock.lot`.

| Trường | Ghi chú |
| --- | --- |
| Lot/Serial Number (`name`) | `L` + ngày sản xuất dạng `yymmdd` |
| Product (`product_id`) | Một lô chỉ thuộc một sản phẩm |
| Expiration Date (`expiration_date`) | Ngày hết hạn, FEFO dựa vào mốc này |
| Best before, Removal, Alert Date (`use_date`, `removal_date`, `alert_date`) | *Alert Date* là ngày lô còn 40% hạn dùng. |
| Remaining Shelf Life (%) (`pl_remaining_shelf_life_pct`) | Trường nhóm thêm, tính theo hôm nay |

### Xe (4)

Menu: *Inventory > Configuration > Delivery Vehicles*. Model `pl.vehicle` của nhóm: *Code*, *Vehicle Type*, *Capacity (kg)*, *Home Warehouse*.

## 2. Dữ liệu giao dịch

Dùng cho: bảng đặc tả dữ liệu ở 3.2 đến 3.7.

| Chứng từ | Model | Mã | Trạng thái | Trường chính |
| --- | --- | --- | --- | --- |
| Báo giá, đơn bán | `sale.order` | `S00084` | Quotation, Quotation Sent, Sales Order, Cancelled | Khách, *Delivery Date* (`commitment_date`), bảng giá, dòng hàng, `pl_credit_state`, `pl_credit_reason` |
| Đơn mua | `purchase.order` | `P00001` | RFQ, RFQ Sent, To Approve, Purchase Order, Cancelled | NCC, *Expected Arrival*, dòng hàng, *Source Document* |
| Phiếu nhập, phiếu xuất | `stock.picking` | `PL/IN/00001`, `PL/OUT/00001` | Draft, Waiting, Ready, Done, Cancelled | Đối tác, *Scheduled Date*, chuyến (`pl_trip_id`), thứ tự điểm (`pl_stop_sequence`), trạng thái soạn (`pl_pick_state`), người soạn, giờ soạn (`pl_pick_user_id`, `pl_pick_date`) |
| Dòng chi tiết phiếu | `stock.move.line` | | | Sản phẩm, lô, ô đi, ô đến, số lượng |
| Tồn theo ô, lô | `stock.quant` | | | Số lượng, đã giữ, *Counted Quantity* |
| Kế hoạch giao, chuyến | `pl.delivery.plan`, `pl.delivery.trip` | `DP/2026/0001` | Draft, Routed, Confirmed | Ngày, kho, xe, điểm dừng, tải, km |
| Batch Transfer | `stock.picking.batch` | `BATCH/00001` | Draft, In progress, Done | Phiếu của một chuyến |
| Hóa đơn bán, NCC, ghi giảm | `account.move` | `INV/2026/00001`, `BILL/2026/12/0001`, `RBILL/...` | Draft, Posted, Cancelled; thanh toán: Not Paid, Partially Paid, Paid | Đối tác, ngày, ngày đến hạn, thuế, còn nợ |
| Thanh toán | `account.payment` | `PCSH1/...`, `PBNK1/...` | | Số tiền, sổ, đối tác |

`pl_moc` chỉ có 81 báo giá và 150 bút toán tồn đầu kỳ. Số liệu báo cáo lấy từ `pl_demo` (ngày mốc 28/12/2026), sau khi chạy [kịch bản demo](06_demo_va_anh.md).

## 3. Báo cáo xem được

Dùng cho: 4.6. Menu đọc từ `pl_moc`. Cột "Ai thấy" tính theo quyền của từng tài khoản, xét cả menu cha, không kể `portal_api`; đọc từ `pl_moc` ngày 26/12/2026. Chạy `setup_purchase.py` bản 28/12/2026 thì `giam_doc` thấy thêm mọi báo cáo trong bảng, kể cả các dashboard. Mô tả từng báo cáo: [bao_cao.md](../bao_cao.md).

| Báo cáo | Menu | Trả lời câu hỏi | Ai thấy | Dữ liệu trên `pl_moc` |
| --- | --- | --- | --- | --- |
| Tồn theo sản phẩm | *Inventory > Reporting > Stock* | Còn bao nhiêu, đã giữ bao nhiêu | `quan_ly_kho`, `admin` | Có |
| Tồn theo ô, lô | *Inventory > Reporting > Locations* | Hàng nằm ở đâu | `quan_ly_kho`, `admin` | Có |
| Giá trị tồn | *Inventory > Reporting > Valuation* | Tồn đáng giá bao nhiêu | `quan_ly_kho`, `admin` | Có |
| Lịch sử di chuyển | *Inventory > Reporting > Moves History* | Lô này từ đâu tới, đi đâu | `quan_ly_kho`, `admin` | Chỉ có tồn đầu kỳ |
| Phân tích di chuyển | *Inventory > Reporting > Moves Analysis* | Lượng nhập, xuất theo thời gian | `quan_ly_kho`, `admin` | Chỉ có tồn đầu kỳ |
| Lô và hạn dùng | *Inventory > Products > Lots / Serial Numbers* | Lô nào sắp hết hạn, còn bao nhiêu % | `thu_kho`, `dieu_phoi`, `quan_ly_kho`, `nv_mua_hang`, `may_quet_kho`, `admin` | Có |
| Hàng cần đặt | *Inventory > Operations > Procurement > Replenishment* | Mã nào dưới Min | `nv_mua_hang`, `quan_ly_kho`, `admin` | Trống, chưa mã nào dưới Min |
| Kế hoạch giao | *Inventory > Delivery Planning > Delivery Plans* | Mỗi xe chở gì, bao nhiêu km | `thu_kho`, `dieu_phoi`, `quan_ly_kho`, `nv_mua_hang`, `may_quet_kho`, `admin` | Trống |
| Phân tích bán hàng | *Sales > Reporting > Sales* | Bán theo khách, hàng, thời gian | `ql_ban_hang`, `admin` | Chỉ có báo giá |
| Phân tích mua hàng | *Purchase > Reporting > Purchase* | Mua theo NCC, hàng | `giam_doc`, `admin` | Trống |
| Phân tích hóa đơn | *Invoicing > Reporting > Management > Invoice Analysis* | Doanh thu, hóa đơn theo khách | `ke_toan`, `admin` | Trống |
| Hóa đơn quá hạn | *Invoicing > Customers > Invoices*, lọc *Overdue* | Ai đang nợ quá hạn | `ke_toan`, `admin` | Trống |
| Bút toán | *Invoicing > Accounting > Journal Entries* | Hạch toán của từng chứng từ | `ke_toan`, `admin` | 150 bút toán đầu kỳ |
| Tuổi nợ | *Invoicing > Reporting > OCA accounting reports > Aged Partner Balance* | Khách nợ bao nhiêu, quá hạn bao lâu | `ke_toan`, `admin` | Trống |
| Dashboard | *Dashboards* | Tổng hợp bán hàng, kho, hóa đơn | Tùy dashboard | Gần như trống |

Bản in: *Loading Sheet* của chuyến, *Delivery Slip*, *Picking Operations*, *Purchase Order*, hóa đơn PDF.

Cùng menu *OCA accounting reports* còn có *Open Items*, *General Ledger*, *Trial Balance*. Chưa có: bản đối chiếu công nợ gửi khách, bảng cân đối kế toán.

**Xem hàng cận date thế nào.** Bộ lọc *Expiration Alerts* ở danh sách lô, *Inventory > Products > Lots / Serial Numbers*. Lô vào danh sách khi còn 40% hạn dùng.

Số lô theo % hạn dùng còn lại trên `pl_demo`, tính tại ngày 26/12/2026 (377 lô):

| Đã hết hạn | 0–30% | 30–40% | 40–50% | 50–60% | 60–70% | Từ 70% |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | 5 | 34 | 88 | 50 | 48 | 150 |

Ba nhóm đầu là 41 lô đang cảnh báo, bằng 11% số lô và 5,7% giá trị tồn (166.391.100 đ trên 2.919.932.300 đ). Trên `pl_moc` bộ lọc ra 120 lô vì dữ liệu ở đó theo ngày mốc 29/10/2026; báo cáo không dùng số này.

## Chỉ số kho vận

Odoo không có sẵn báo cáo cho các chỉ số dưới đây, trừ khi ghi khác. Có thể tính từ dữ liệu đang có.

| Chỉ số | Cách tính | Lấy ở đâu |
| --- | --- | --- |
| Tỷ lệ giao đủ | Tổng *Qty Delivered* / tổng *Qty Ordered* của đơn đã xác nhận | *Sales > Reporting > Sales* |
| Tỷ lệ đơn giao đủ | Số đơn có mọi dòng giao đủ / số đơn đã xác nhận | Xuất dòng đơn bán ra bảng tính |
| Độ chính xác tồn kho | Số dòng đếm khớp / tổng số dòng đã đếm | *Moves History*: "Product Quantity Confirmed" là khớp, "Product Quantity Updated" là lệch |
| Mức dùng tải xe | *Load (%)* của từng chuyến | Có sẵn trên kế hoạch giao |
| Km mỗi chuyến | *Total km* | Có sẵn trên kế hoạch giao, là số ước lượng |
| Giá trị hàng hết hạn | Tồn của lô quá hạn × giá vốn | Xuất tồn theo lô ra bảng tính |

Khi tính độ chính xác tồn phải loại tồn đầu kỳ, vì lúc nạp dữ liệu Odoo cũng ghi "Product Quantity Updated".

TODO: cần bổ sung - giá trị các chỉ số sau khi chạy đủ một ngày bán hàng trên bản demo.
