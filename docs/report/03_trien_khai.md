# Triển khai hệ thống

## 1. Hạ tầng

Dùng cho: 4.1.

**Đã chạy thật** ở hai nơi, cùng một bộ Docker Compose: máy của thành viên (dùng để phát triển, demo, chụp ảnh) và một máy ảo Azure mở ra Internet.

### Máy của thành viên

| Thành phần | Phiên bản | Vai trò | Cổng trên máy |
| --- | --- | --- | --- |
| `odoo` | `odoo:18.0-20260926` (Community) | Ứng dụng ERP | 127.0.0.1:8069 |
| `db` | `postgres:15.19-bookworm` | Cơ sở dữ liệu | Không mở |
| `portal` | NestJS 11, React 19, chung một container | Website đặt hàng cho khách | 127.0.0.1:3000 |
| `caddy` | `caddy:2.11.9-alpine` | HTTPS cho điện thoại, chỉ bật khi cần | 8443, 8080 |

- Image Odoo và PostgreSQL ghim theo digest, nên các máy chạy cùng phiên bản: [odoo_version.md](../odoo_version.md).
- Dữ liệu nằm trong hai volume, một cho PostgreSQL và một cho file của Odoo. Code nhóm và OCA gắn vào container ở chế độ chỉ đọc.
- Odoo chạy một tiến trình (`workers = 0`), đủ cho demo, chưa phải cấu hình cho nhiều người dùng.
- Máy kiểm lần này: Apple M5 Pro, RAM 24 GB, macOS 26. Cách cài: [docker_setup.md](../docker_setup.md).

TODO: cần bổ sung - cấu hình máy dùng để demo, nếu khác máy trên.

### Máy ảo Azure

Chạy từ ngày 26/12/2026.

| Mục | Giá trị |
| --- | --- |
| Máy | Azure VM `Standard_B2als_v2`: 2 vCPU, RAM 4 GB, ổ Standard SSD 64 GB, vùng Malaysia West |
| Hệ điều hành | Ubuntu Server 24.04 LTS |
| Odoo và trang quét | https://erp.phanlam.id.vn, trang quét ở `/scan` |
| Portal khách hàng | https://portal.phanlam.id.vn |
| HTTPS | Caddy tự lấy chứng chỉ Let's Encrypt cho cả hai tên |
| Cổng mở ra Internet | 22 (SSH, chỉ nhận key), 80, 443. Odoo, portal, PostgreSQL không mở trực tiếp |
| Chi phí máy ảo | 0,0428 USD/giờ theo trang tạo máy ngày 26/12/2026, khoảng 31 USD/tháng nếu chạy liên tục, chưa gồm ổ đĩa và IP |

- Dữ liệu trên server là bản sao `pl_moc` ngày 26/12/2026. Số liệu, ảnh và kịch bản trong báo cáo vẫn lấy từ `pl_demo` trên máy của nhóm, nên không khớp với số trên server.
- Cả bốn thành phần chạy trên một máy, không có máy dự phòng: máy hỏng thì hệ thống ngừng.
- Chưa thử tải với nhiều người dùng cùng lúc.
- Cách dựng: [deploy.md](../deploy.md).

## 2. So sánh mô hình triển khai

Dùng cho: 2.2.3 hoặc 4.1.

| Tiêu chí | Cloud (thuê dịch vụ Odoo) | On-premise (tự đặt máy chủ) | Hybrid |
| --- | --- | --- | --- |
| Ai giữ máy chủ, dữ liệu | Nhà cung cấp | Công ty | Chia hai nơi |
| Chi phí ban đầu | Thấp | Cao: máy, mạng, điện dự phòng | Trung bình |
| Chi phí hằng tháng | Phí theo người dùng hoặc gói | Điện, bảo trì, người quản trị | Cả hai loại |
| Người vận hành | Ít | Cần người biết hệ thống | Cần, phức tạp nhất |
| Cài module tự viết và OCA | Tùy gói | Tự do | Tự do ở phần tự giữ |
| Khi mất Internet | Ngừng làm việc | Kho trong mạng nội bộ vẫn chạy | Tùy phần đặt ở đâu |
| Backup, cập nhật | Nhà cung cấp lo phần lớn | Công ty tự làm | Phải làm ở cả hai |

TODO: cần bổ sung - nguồn và bảng giá có ngày tra cứu (Odoo Online, Odoo.sh, VPS), và gói nào cho cài module riêng.

**Nhóm chọn tự host bằng Docker.** Lý do:

1. Dùng Odoo Community, có 8 module tự viết và các module OCA, nên cần toàn quyền cài đặt.
2. Không mất phí bản quyền, phù hợp đồ án.
3. Cùng một bộ Docker Compose chạy được trên máy cá nhân, và trên máy ảo Azure.

Đây là tự quản lý phần mềm. Đặt ở máy trong công ty thì là on-premise. Bản trên Azure là máy chủ đi thuê nhưng nhóm vẫn tự quản lý Odoo, không nên gọi là dùng dịch vụ Odoo Cloud.

Đánh đổi: nhóm phải tự lo backup, cập nhật, bảo mật ([04_bao_mat.md](04_bao_mat.md)).

## 3. Module đã cài

Dùng cho: 2.2.3, 4.2. Đọc từ `pl_moc` ngày 26/12/2026, sau khi nâng cấp: 90 module, gồm cả module phụ thuộc.

| Phân hệ | Module chính | Dùng để |
| --- | --- | --- |
| Bán hàng | `sale_management`, `sale_stock` | Báo giá, đơn bán, bảng giá, hạn mức |
| Mua hàng | `purchase`, `purchase_stock` | RFQ, đơn mua, duyệt, Min/Max |
| Kho | `stock`, `stock_account`, `stock_picking_batch`, `product_expiry` | Tồn theo ô, lô, hạn dùng, định giá, gom phiếu theo chuyến |
| Kế toán | `account`, `l10n_vn` | Hóa đơn, thanh toán, hệ thống tài khoản Việt Nam. Trên Community, app tên là *Invoicing* |
| Báo cáo kế toán (OCA) | `account_financial_report` | Tuổi nợ, sổ cái, cân đối phát sinh |
| Bảo mật | `auditlog` (OCA), `auth_password_policy` | Nhật ký thay đổi, độ dài mật khẩu tối thiểu |
| Mã vạch (OCA) | `stock_barcodes`, `stock_move_line_qty_picked`, `web_widget_numeric_step` | Màn hình quét |
| Khác | `portal`, `auth_totp`, `spreadsheet_dashboard` | Tài khoản khách, xác thực hai lớp, dashboard |

Có mã nguồn nhưng không cài: `partner_statement`.

## 4. Cấu hình

Dùng cho: 3.1.2, 4.2.

| Cấu hình | Giá trị trên `pl_moc` | Đặt bằng |
| --- | --- | --- |
| Kho | 1 kho `PL`, nhập 1 bước, xuất 1 bước, 6 dãy, 240 ô | `scripts/seed_import.py` |
| Lô, hạn dùng, FEFO | Bật cho mọi sản phẩm; 22 nhóm hàng FEFO | `seed_import.py`, `setup_warehouse.py` |
| Giá vốn | FIFO, định giá tự động; tài khoản 1560, 1510, 1570 | `setup_warehouse.py` |
| Hóa đơn bán | Theo số đã giao | `seed_import.py` |
| Hóa đơn mua | Theo số đã nhận | `seed_import.py` |
| Hạn mức công nợ | Bật *Sales Credit Limit* | `seed_import.py` |
| Duyệt đơn mua | Hai bước, ngưỡng 0 đ | `setup_purchase.py` |
| Thứ tự quét | Ô → sản phẩm → lô | `setup_barcode.py` |
| Min/Max | 15 mã, *Manual* | `seed_import.py` |
| Cảnh báo cận date | Khi lô còn 40% hạn dùng | `seed_import.py` |
| Mật khẩu tối thiểu, nhật ký | 10 ký tự; 6 loại dữ liệu | `setup_security.py` |
| Tài khoản kế toán, thủ kho, điều phối, quản lý kho | `ke_toan`, `thu_kho`, `dieu_phoi`, `quan_ly_kho` | `setup_roles.py` |
| Tài khoản bán hàng, mua hàng, máy quét, portal | Xem [04_bao_mat.md](04_bao_mat.md#1-tài-khoản-và-vai-trò) | `setup_sales.py`, `setup_purchase.py`, `setup_barcode.py`, `setup_portal.py` |

Cấu hình đặt bằng script nên dựng lại được. `scripts/rebuild_main_db.py` dựng database mới từ đầu, kiểm tra, rồi mới thay bản cũ ([seed.md](../seed.md#dựng-lại-database-chính)).

Chưa cấu hình: tên công ty còn là "My Company", chưa bật tiếng Việt, chưa có mail server.

## 5. Dữ liệu demo

Dùng cho: 4.3.

| Dữ liệu | Số lượng trên `pl_moc` |
| --- | --- |
| Sản phẩm, nhóm hàng, nhà cung cấp | 150, 22, 6 |
| Khách hàng | 300: 180 tạp hóa, 60 minimart, 30 quán ăn, 15 khách sạn, 15 căn tin khu công nghiệp |
| Lô hàng | 377, giá trị tồn 2.919.932.300 đ |
| Xe | 4: hai xe 1,5 tấn, hai xe 2,5 tấn |
| Báo giá | 81, chưa xác nhận |

- Danh mục sản phẩm lấy từ danh mục thật rồi thu gọn. Khách hàng, tọa độ, đơn, giá, tồn là dữ liệu sinh ra. Nguồn từng loại: [seed_data.md](../seed_data.md).
- Quy trình: `gen_seed.py` sinh CSV, `seed_import.py` nạp qua XML-RPC. Cách chạy: [seed.md](../seed.md).
- Mọi ngày tính theo ngày mốc 29/10/2026. Demo muộn thì phải sinh lại với ngày mốc mới, vì lô sẽ hết hạn dần.

## 6. Phần nhóm tự phát triển

Dùng cho: 4.4. Tám module Odoo, đều đã cài trên `pl_moc`, và một website riêng.

| Module | Làm gì | Vì sao Odoo chuẩn chưa đủ | Tài liệu |
| --- | --- | --- | --- |
| `pl_delivery_route` | Chia phiếu xuất cho xe, sắp thứ tự điểm, link bản đồ, phiếu xếp hàng | Community không có lập tuyến | [delivery_route.md](../delivery_route.md) |
| `pl_fefo_pick` | Giữ lô còn đủ hạn dùng theo từng khách | FEFO chuẩn chỉ xét lô nào hết hạn trước | [fefo_pick.md](../fefo_pick.md) |
| `pl_credit_hold` | Giữ đơn vượt hạn mức hoặc có nợ quá hạn, chờ quản lý duyệt | Odoo chuẩn chỉ cảnh báo | [credit_hold.md](../credit_hold.md) |
| `pl_scan_mobile` | Trang quét `/scan` cho điện thoại; tách soạn khỏi giao; nhập HSD khi nhận; chỉ quản lý kho duyệt kiểm kê | Giao diện quét của OCA nhiều bước trên màn hình nhỏ, và Validate ngay khi quét xong | [barcode.md](../barcode.md#trang-quét-trên-điện-thoại) |
| `pl_barcode_camera` | Quét bằng camera trong app *Barcodes* | Module OCA nhận mã từ máy quét, chưa có nút camera | [barcode.md](../barcode.md#quét-bằng-camera) |
| `pl_product_barcode` | Nút *Generate Barcode* | Tạo mã cho hàng chưa có mã | [barcode.md](../barcode.md) |
| `pl_purchase_replenish` | Cho NV mua hàng dùng *Replenishment* | Odoo chỉ cho quản lý kho mở màn hình này | [p2p_check.md](../p2p_check.md#quy-tắc-tồn-minmax) |
| `pl_base` | Module nền của nhóm | | [README](../../README.md) |

**Portal đặt hàng** (`portal/`): backend NestJS, giao diện React, gọi Odoo qua JSON-RPC. Khách xem giá, đặt hàng, sửa hoặc hủy đơn chưa duyệt, xem công nợ, tải hóa đơn. Portal không có database riêng, dữ liệu vẫn nằm ở Odoo. Tài liệu: [portal/README.md](../../portal/README.md).

## 7. Kiểm thử và CI/CD

Dùng cho: 4.1, 4.4.

| Phần | Trạng thái | Nội dung |
| --- | --- | --- |
| CI trên GitHub Actions | **Đã chạy thật**, xanh trên `main`, lần gần nhất 26/12/2026 | Kiểm cú pháp, manifest, unit test; lint, test, build portal; dựng Odoo và PostgreSQL thật, cài và cập nhật mọi module của nhóm |
| Deploy tự động | **Đã chạy thật** ngày 26/12/2026, chạy tay từ GitHub Actions ([log](https://github.com/Paulhoang8326/IS336-R11-G10-ERP/actions/runs/51937065070)) | Merge vào `main` và CI xanh thì tự SSH vào server, sao lưu, cập nhật module, kiểm tra Odoo và portal. Odoo ngừng khoảng nửa phút mỗi lần |
| Script kiểm tra nghiệp vụ | **Đã chạy tay**, kết quả và ngày ghi trong từng tài liệu | `check_o2c.py`, `check_p2p.py`, `check_fefo.py`, `check_route.py`, `check_barcode.py`, `check_scan_mobile.py`, `check_reorder.py`, `check_po_approval.py`, `check_credit_hold.py`, `check_portal.py`, `check_roles.py`, `check_warehouse_flow.py`, `check_demo.py` |

Các script `check_*` nhân bản `pl_moc`, chạy thử trên bản đó rồi xóa. CI chưa chạy các script này vì cần dữ liệu demo. Ngày 25/12/2026 chạy lại toàn bộ trên nhánh `fix/warehouse-flow`: đều PASS ([kết quả](00_doi_chieu.md#kết-quả-kiểm-tra-sau-khi-sửa)). Nhánh này đã vào `main` ngày 26/12/2026.
