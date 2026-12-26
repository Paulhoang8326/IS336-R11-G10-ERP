# Đối chiếu báo cáo, BPMN và hệ thống thật

Dùng cho: rà lại chương 1, 3, 4 của báo cáo và các sơ đồ BPMN trước khi viết tiếp. Nội dung để đưa vào báo cáo nằm ở các file 01 đến 06 cùng thư mục.

## Cập nhật sau khi sửa hệ thống

Các bảng "12 giả thuyết" và "Chỗ lệch khác" bên dưới ghi hiện trạng của `main` (`7ff3fb8`), giữ nguyên làm bằng chứng. Sau đó nhóm đã sửa hệ thống trên nhánh `fix/warehouse-flow`, ngày 25/12/2026. Bảng này là trạng thái mới, dùng để vẽ BPMN và viết báo cáo.

**Nhánh đã vào `main` và `pl_moc` đã nâng cấp theo, ngày 26/12/2026.** Dữ liệu nghiệp vụ trên `pl_moc` giữ nguyên. Ảnh và số liệu báo cáo vẫn lấy từ `pl_demo`, không lấy từ `pl_moc`.

| Dòng cũ | Trước | Nay | Còn phải sửa ở báo cáo, BPMN |
| --- | --- | --- | --- |
| 1, 24 | `/scan` Validate ngay khi soạn xong | Soạn chỉ ghi *Picked* hoặc *Picked Short*. Điều phối ghi số khách nhận rồi Validate | Trình tự đã khớp. Ghi rõ người Validate là **điều phối**, thêm trạng thái đã soạn |
| 2, 36 | Phiếu soạn xong rời kế hoạch và batch | Phiếu vẫn Ready, giữ chuyến và batch tới khi Validate | Không |
| 30 | `/scan` không hiện ô gợi ý | Hiện ô gợi ý theo putaway trước bước quét ô. Quét ô khác thì báo khác gợi ý, vẫn nhận | 3.4.2.1 bước 3, 4: thêm "xem ô gợi ý, quét ô". BPMN nhập kho sửa theo |
| 3 | Nhận lô mới không nhập được HSD | Bắt buộc nhập HSD; dưới 70% phải xác nhận; hết hạn thì từ chối; lô đã có không bị ghi đè | 3.4: mô tả bước nhập HSD và cảnh báo. Mức 70% nay hệ thống cảnh báo, người nhận quyết định |
| 9 | Chưa có báo cáo tuổi nợ, nhật ký | Đã cài: *Aged Partner Balance*, `auditlog` | Sửa tên "Aged Receivable" thành *Aged Partner Balance* |
| 25 | Hạn mức chưa cộng đơn chưa xuất hóa đơn | Đã cộng, đơn đang xét chỉ tính một lần | 3.2: nêu đủ công thức |
| 31 | Ngày cảnh báo trùng ngày hết hạn | Cảnh báo khi lô còn 40% hạn dùng | 3.4.2.2 dòng 5: "còn 40% hạn dùng" |
| 37, 41, 44 | Thiếu tài khoản kế toán, thủ kho, điều phối, quản lý kho | Có `ke_toan`, `thu_kho`, `dieu_phoi`, `quan_ly_kho`. Chỉ điều phối và quản lý kho lập kế hoạch giao | Dùng đúng tên vai trò ở các lane |
| 40 | Ai trong kho cũng Apply được kiểm kê | Chỉ quản lý kho, chặn ở server | Đã khớp BPMN |

Vẫn như cũ, phải sửa báo cáo và BPMN: các dòng 4 đến 8, 10 đến 23, 26 đến 29, 32 đến 35, 39, 42, 43, 45 đến 51. Trong đó dòng 29 (phiếu nhập tự hoàn tất khi nhận đủ) là cố ý giữ.

**Hạn chế còn lại**, nên nêu trong báo cáo:

- Cảnh báo lô dưới 70% hạn dùng chỉ có ở `/scan`, không có khi nhận trên form Odoo.
- Soạn thiếu thì phần chưa lấy được nhả ra cho đơn khác giữ. Nếu thiếu vì không thấy hàng trên kệ, kho phải kiểm kê lại ô đó; hệ thống không tự nhắc.
- Chưa thử `/scan` bản mới bằng camera iPhone thật.
- Bộ đọc mã có sẵn trong Odoo (ZXing 0.20) không đọc được Code 128 khi bên trái nhãn có vùng tối. Khi quét để nhãn trên nền sáng.
- Ô gợi ý là ô dùng gần nhất của sản phẩm trong dãy, không xét ô còn chỗ hay không.

### Kết quả kiểm tra sau khi sửa

Chạy ngày 25/12/2026 trên bộ Docker tách riêng, dữ liệu khôi phục từ backup của `pl_moc`, đăng nhập đúng tài khoản từng vai trò. Ngày 26/12/2026, sau khi nâng cấp `pl_moc`, 11 script `check_*` chạy lại trên bản sao của nó đều PASS (chưa chạy lại `check_portal.py`, `check_demo.py`).

| Ca | Kết quả |
| --- | --- |
| Đặt 10, soạn 10, khách nhận 8, *No Backorder* | Đạt. Soạn xong tồn 30, chưa đổi. Validate xong tồn 22, không có backorder, hóa đơn 8 |
| Soạn thiếu 4/12, giao có backorder | Đạt. Giao đúng 4 của lô đã lấy; backorder giữ đúng 8 của lô còn lại; giao tiếp đủ 12 |
| Phiếu đã soạn vẫn trong chuyến và Batch Transfer | Đạt, cả phiếu đủ và phiếu thiếu |
| Hai lô khác HSD, lô hết hạn trước nhập sau | Đạt. Lần xuất sau lấy lô hết hạn trước |
| Máy quét, thủ kho, NV mua hàng Validate phiếu giao khách | Bị từ chối ở cả 6 đường gọi. Điều phối, quản lý kho được |
| Thủ kho Validate phiếu nhập, phiếu trả nhà cung cấp | Được |
| Máy quét, thủ kho Apply kiểm kê | Bị từ chối ở cả 4 đường gọi, số đếm vẫn giữ. Quản lý kho được |
| Đơn đang xét tính một lần trong hạn mức | Đạt với cả 81 đơn ngày mốc; 5 đơn bị giữ |
| Lô đang cảnh báo trên `pl_demo`, tại ngày 26/12/2026 | 41 trên 377 lô (11%), 5,7% giá trị tồn |
| Ô gợi ý khi nhận hàng | Đạt. Đúng ô putaway trên phiếu; quét ô khác thì báo khác gợi ý ở cả bước sau, vẫn nhận được |

Script: `scripts/check_warehouse_flow.py` và mọi `scripts/check_*.py` khác đều PASS. Ngoài ra đã bấm thử trên trình duyệt, với database thử: nhận hàng có cảnh báo hạn, soạn đủ, soạn thiếu, điều phối sửa số lượng rồi Validate, thủ kho bị từ chối. Ngày 26/12/2026 bấm trọn kịch bản trên `pl_demo` khi chụp ảnh: [06](06_demo_va_anh.md#kịch-bản-đầu--cuối). Chưa thử lại bằng camera iPhone thật.

Ba kỳ vọng của test cũ đã đổi, do luồng đổi: `check_scan_mobile.py` (soạn xong phiếu chưa Done, tồn chưa trừ; lô mới phải có HSD), `check_roles.py` (thủ kho không còn hoàn tất phiếu giao khách, việc này chuyển cho điều phối), `check_demo.py` (bước 3, 10, 11 theo hai điều trên).

## Cách kiểm

- Ngày kiểm: 25/12/2026, trên nhánh `docs/report-notes`, tạo từ `main` tại commit `7ff3fb8`.
- **Code**: đọc trên `main`. Bằng chứng ghi dạng `file:dòng`.
- **`pl_moc`**: chỉ đọc bằng SQL, không ghi gì.
- **Chạy thử**: nhân bản `pl_moc` thành `pl_report_check`, tắt cron, chạy Odoo riêng ở cổng khác, đăng nhập bằng đúng tài khoản từng vai trò rồi thao tác qua XML-RPC và API của trang `/scan`. Trong bảng gọi là "chạy thử 25/12". Xong việc thì xóa bản này. Bản được dựng lại một lần giữa chừng, nên số chứng từ ở file này (vd `S00084`) không trùng với số trong [06_demo_va_anh.md](06_demo_va_anh.md).
- Đường dẫn không bắt đầu bằng `custom_addons/`, `portal/`, `scripts/` hay `.github/` là mã nguồn Odoo trong image `odoo:18.0-20260926`.
- Chưa bấm từng nút trên giao diện. XML-RPC gọi cùng hàm với nút, nhưng chưa thay được ảnh chụp màn hình.
- Báo cáo đọc từ `BaoCao_DoAn_ERP_PhanLam.docx`. Mục của báo cáo ghi theo số mục, vd "3.2.2.1 bước 9".
- Thư mục BPMN có 7 file, không phải 6: nhập kho có hai bản `quy-trinh-nhap-kho.drawio` và `quy-trinh-nhap-kho-v2.drawio`.

## 12 giả thuyết

Kết quả: 11 đúng, 1 sai (số 11), 0 chưa kiểm được. Trong 11 ý đúng, số 3, 4, 5, 6 và 9 cần thêm điều kiện, ghi ngay trong bảng.

| # | Giả thuyết | Kết quả | Bằng chứng | Mục báo cáo và BPMN phải sửa |
| --- | --- | --- | --- | --- |
| 1 | `/scan`: phiếu xuất quét đủ thì tự Validate, trừ tồn và tăng `qty_delivered` trước khi xe giao | **Đúng** | `custom_addons/pl_scan_mobile/controllers/main.py:274-281` (`_xong_neu_du`) gọi `_hoan_tat`, dòng 288 gọi `action_validate_picking()`. Chạy thử 25/12: quét ô, sản phẩm, lô của `PL/OUT/00003` thì phiếu sang Done, `qty_delivered` từ 0 lên 2, sinh bút toán Nợ 1570 / Có 1560 | 3.2.2.1 bước 7 đến 10; 3.5.2.1 bước 7, 8; 3.7.2.1 bước 1. BPMN bán hàng ("Ghi nhận SL khách thực nhận, Validate phiếu xuất"), BPMN xuất kho ("Soạn hàng theo phiếu xếp hàng"). Sửa theo hướng nào: xem [quyết định 1](#1-thời-điểm-validate-phiếu-xuất) |
| 2 | Module tuyến chỉ lấy phiếu xuất Ready | **Đúng** | `custom_addons/pl_delivery_route/models/pl_delivery_plan.py:93-100`: điều kiện `state = assigned`. Chạy thử 25/12: kế hoạch 1 có 7 phiếu; soạn một phiếu bằng `/scan` rồi lập lại thì còn 6. Ảnh hưởng của hai cách sửa: xem [bên dưới](#ảnh-hưởng-khi-đổi-luồng-xuất-giả-thuyết-2) | 3.5.2.1 bước 2 (cần ghi rõ "phiếu Ready, chưa soạn xong"); 3.1.2 (số bước xuất) |
| 3 | Nhận lô mới qua quét: HSD tự tính, không có bước nhập HSD; Odoo không chặn lô dưới 70% | **Đúng** với `/scan`. Trên form Odoo thì nhập được HSD | Tùy chọn quét nhập trên `pl_moc` chỉ có ô, sản phẩm, lô, số lượng. Odoo tính HSD = ngày dự kiến của phiếu + *Expiration Time* (`product_expiry/models/stock_move_line.py:31-40`). Chạy thử 25/12: lô `LTEST01` tự có HSD 20/06/2028 (540 ngày); lô `LCAN10` nhập trên Odoo với HSD chỉ còn 10% vẫn Validate được, không cảnh báo | 3.4.2.1 bước 2; 3.4.2.2 dòng 4; 3.4.3.2 dòng 1. BPMN nhập kho bản 1 và v2 (NK-02). Ghi rõ "70% là quy định của kho, người kiểm" |
| 4 | Thứ tự quét là bin → sản phẩm → lô, sai thứ tự bị từ chối | **Đúng** cho nhập, xuất, kiểm kê. Chuyển nội bộ dùng cấu hình khác | Bảng `stock_barcodes_option` trên `pl_moc`: step 1 ô, step 2 sản phẩm, step 3 lô. Chạy thử 25/12: quét sản phẩm trước ô, quét lô trước sản phẩm đều báo "Mã không đúng bước đang quét" | 3.4.2.1 bước 1 và 4 (đang ghi sản phẩm trước, bin sau cùng); 3.5.2.1 bước 7 và 3.6.2.1 bước 2 (thiếu bước quét sản phẩm). BPMN nhập kho (NK-01, NK-04), xuất kho, kiểm kê |
| 5 | `pl_credit_hold` giữ đơn khi vượt hạn mức hoặc có hóa đơn quá hạn; Duyệt thì tự xác nhận, Từ chối thì hủy | **Đúng**. Quản lý tự bấm *Confirm* thì đơn qua thẳng, không bị giữ | `services/credit_check.py:162`; `models/sale_order.py:243-300` (xác nhận, dòng 271 là quản lý), `:313-326` (duyệt), `:328-341` (từ chối), đều trong `custom_addons/pl_credit_hold/`. Chạy thử 25/12 đủ bốn trường hợp: `S00084` duyệt → `sale`; `S00085` từ chối → `cancel`; `S00087` bị giữ chỉ vì hóa đơn quá hạn; `S00086` quản lý tự xác nhận → `sale` | 3.2.2.1 bước 3, 4, 5; 3.2.2.2 dòng 10, 11; 3.2.3.2 dòng 1, 2; 3.7.3.2 dòng 2. BPMN bán hàng (thứ tự kiểm tra và nhánh Từ chối) |
| 6 | Mọi PO phải do giám đốc duyệt (ngưỡng 0) | **Đúng**. Người có Purchase / Administrator (`giam_doc`, `admin`) tự lập thì đơn qua thẳng | `res_company` trên `pl_moc`: `two_step`, ngưỡng 0. Chạy thử 25/12: đơn 1.080 đ của `nv_mua_hang` dừng ở *To Approve*, NV tự bấm duyệt không đổi gì, `giam_doc` duyệt thì sang *Purchase Order* | 3.3.2.1 bước 3, 4; 3.3.2.2 dòng 8; 3.3.3.2 dòng 4; 1.4 và 3.1.3 (lane). BPMN mua hàng (gateway "Vượt mức phải duyệt?" và lane "Quản lý mua hàng") |
| 7 | Min/Max: 15 mã, Manual; NV bấm Order, Odoo không tự sinh RFQ | **Đúng** | `stock_warehouse_orderpoint` trên `pl_moc`: 15 dòng, đều `manual`. Chạy thử 25/12: đẩy một mã xuống dưới Min rồi chạy lịch mua hàng của Odoo, số đơn mua không đổi (3 → 3); `nv_mua_hang` bấm *Order* thì có RFQ `P00004`, nguồn `OP/00001` | 3.3.2.1 bước 1 (đang ghi Odoo chạy định kỳ); 3.3.2.2 dòng 7. BPMN mua hàng (start timer và bước Odoo tạo RFQ) |
| 8 | PO được duyệt thì Odoo không tự gửi email cho NCC | **Đúng** | `purchase/models/purchase_order.py:528-532` (`button_approve`) chỉ đổi trạng thái. Chạy thử 25/12 với NCC có email: duyệt xong không có email hay thông báo nào cho NCC. `pl_moc` cũng chưa có mail server, và 6 NCC chưa có email | 3.3.2.1 bước 5. BPMN mua hàng ("gửi PO cho NCC qua email"). Sửa thành: NV mua hàng bấm *Send PO by Email* hoặc in PDF gửi NCC |
| 9 | `pl_moc` chưa cài `account_financial_report` và `auditlog` | **Đúng**. Mã nguồn của cả hai đã có trong `oca/` | `ir_module_module` trên `pl_moc`: cả hai `uninstalled`. Không có menu tuổi nợ; menu *Invoicing > Reporting* chỉ có *Invoice Analysis*, *Audit Trail*, *Analytic Report* | 3.7.2.2 dòng 10; 3.7.3.1; 3.7.3.2 dòng 2 (đều nhắc Aged Receivable); 4.6 |
| 10 | Ngưỡng hạn dùng khi giao là 30/50/60% theo nhóm | **Đúng** | `pl_moc`: tạp hóa 180 khách và quán ăn 30 khách 30%; minimart 60 khách 50%; khách sạn 15 khách và căn tin KCN 15 khách 60% | 1.8 (đang ghi "hiện là 30%"). Mục 3.5.2.1 và BPMN xuất kho đã đúng |
| 11 | Có 9 module `pl_*` và một portal riêng | **Sai**: có **8** module, portal riêng là đúng | `custom_addons/` có 8 thư mục `pl_*`; mọi nhánh trong repo cũng chỉ có 8 tên này. Cả 8 đã cài trên `pl_moc`: `pl_barcode_camera`, `pl_base`, `pl_credit_hold`, `pl_delivery_route`, `pl_fefo_pick`, `pl_product_barcode`, `pl_purchase_replenish`, `pl_scan_mobile`. Portal nằm ở `portal/` (NestJS + React), không phải module Odoo | 1.1 (đang ghi "tự viết thêm một module"); 1.7; 2.2.3; 4.2; 4.4 |
| 12 | Deploy lên VPS chưa chạy thật | **Đúng**. CI thì đã chạy thật | `gh run list` ngày 25/12: các lần `CI` đều xanh (gần nhất 08/12/2026); mọi lần `Deploy` là `skipped`; repo có 0 deployment. `.github/workflows/deploy.yml:23` chỉ chạy khi `DEPLOY_ENABLED` là `true` | 4.1. **Cập nhật 26/12/2026: đã deploy thật** lên Azure, xem [03](03_trien_khai.md#1-hạ-tầng) |

### Ảnh hưởng khi đổi luồng xuất (giả thuyết 2)

| | (a) Sửa `/scan`: phiếu xuất chỉ ghi "đã soạn" | (b) Chuyển kho sang xuất 2 bước (Pick, rồi Delivery) |
| --- | --- | --- |
| Phiếu xuất sau khi soạn | Vẫn Ready, nên vẫn vào được kế hoạch giao. Soạn trước hay sau khi lập tuyến đều được | Chạy thử 25/12: sau *Confirm* chỉ có `PL/PICK/00001`. Phiếu `PL/OUT` **chưa tồn tại** cho tới khi Pick xong, nên kế hoạch giao không thấy đơn nào chưa soạn |
| Thứ tự làm việc | Giữ như BPMN hiện tại: lập tuyến, soạn theo chuyến, giao, Validate | Phải đảo: soạn hết, rồi mới lập tuyến. Phiếu xếp hàng theo chuyến không dùng để soạn được nữa |
| Trừ tồn, `qty_delivered` | Lúc Validate, sau khi khách nhận | Pick chuyển hàng sang `PL/Output`, chưa có bút toán, `qty_delivered` vẫn 0. Trừ tồn và tăng số đã giao lúc Validate `PL/OUT` |
| Phải sửa code | `_xong_neu_du` và `_hoan_tat` trong `pl_scan_mobile`; thêm cách phân biệt "đã soạn" trong danh sách phiếu | `LOAI` trong `pl_scan_mobile` (chỉ biết `in_type_id`, `out_type_id`); cấu hình quét cho Pick; các script `check_route.py`, `check_o2c.py`, `check_scan_mobile.py` |
| `pl_fefo_pick` | Không đổi | Vẫn đúng ở bước Pick (`custom_addons/pl_fefo_pick/models/stock_move.py:9-22`) |
| Rủi ro | Cần thêm một người bấm Validate cuối ngày, nếu quên thì tồn sai | Đổi cấu hình kho, phải dựng lại dữ liệu và chạy lại mọi kiểm tra |

## Chỗ lệch khác giữa báo cáo, BPMN và hệ thống

"Mức" cho biết việc cần làm: **Sai** là sai so với hệ thống hoặc sai nghiệp vụ, phải sửa; **Thiếu** là hệ thống có mà báo cáo chưa nhắc; **Làm rõ** là câu chữ dễ hiểu nhầm.

### Chương 1

| # | Báo cáo đang ghi | Hệ thống thật và bằng chứng | Mức | Sửa ở |
| --- | --- | --- | --- | --- |
| 13 | Nhóm tự viết thêm một module cho phần sắp tuyến | 8 module tự viết và một portal (giả thuyết 11) | Thiếu | 1.1 |
| 14 | Mục 1.2 ghi ba kho ở hai địa điểm, 3.1.3 ghi "Gộp 2 kho thực tế thành 1 kho" | Hai mục mâu thuẫn. Nhóm xác nhận đúng là 3 kho ở 2 địa điểm. Trên Odoo có 1 kho `PL` | Sai | 3.1.3 |
| 15 | Bảng 1.1 không có portal đặt hàng, trang quét trên điện thoại, duyệt công nợ | Portal đã chạy trên bản nhân bản (`scripts/check_portal.py`) và `pl_moc` có 3 tài khoản khách portal | Thiếu | 1.7 |
| 16 | Đơn đến từ hai kênh: đi tuyến và điện thoại/Zalo | Mô tả hiện trạng thì đúng. TO-BE có thêm kênh portal, tạo báo giá nháp với *Source Document* là `Portal` (`portal/backend/src/orders/orders.service.ts`) | Thiếu | 1.7 hoặc 3.2; không sửa 1.3 vì đó là hiện trạng |
| 17 | "Một sản phẩm thường có hai đơn vị tính" | Trên Odoo cả 150 mã có đơn vị *Units*; thùng là quy cách đóng gói (`product.packaging`), 146 mã có | Làm rõ | 1.6, 3.1.2 |
| 18 | Mục tiêu "Truy xuất được một lô: nhập từ đơn mua nào" | Đúng với lô nhận từ đơn mua. 377 lô tồn đầu kỳ của `pl_moc` không có đơn mua | Làm rõ | 1.8, 4.5: demo truy xuất phải dùng lô vừa nhập |
| 19 | 1.4: quy trình mua dùng lane nhân viên mua hàng và quản lý mua hàng | Hệ thống có `nv_mua_hang` và `giam_doc`, không có vai "quản lý mua hàng" | Sai | 1.4, 3.1.3, 3.3, BPMN mua hàng |

Số liệu demo ở 1.6 khớp `pl_moc`: 150 mã, 6 NCC, 300 khách, 4 xe (2 xe 1,5 tấn và 2 xe 2,5 tấn), 1 kho. Đơn bán là 81 báo giá: 80 đơn thường và 1 đơn cố ý quá tải.

### Mục 3.2 Bán hàng và BPMN bán hàng

| # | Báo cáo, BPMN đang ghi | Hệ thống thật và bằng chứng | Mức | Sửa ở |
| --- | --- | --- | --- | --- |
| 20 | Kiểm tra hạn mức, duyệt, rồi NV mới bấm Confirm | NV bấm *Confirm* trước, lúc đó module mới xét. Duyệt xong Odoo tự xác nhận, NV không bấm lại (giả thuyết 5) | Sai | 3.2.2.1 bước 3 đến 5; BPMN |
| 21 | Hủy hoặc giữ chờ khi quản lý không duyệt | Bấm *Reject Credit* thì đơn sang *Cancelled*. Muốn chờ thì không bấm gì, đơn vẫn là báo giá ở trạng thái *Pending Credit Approval*. Trên `pl_moc` giao diện tiếng Anh nên nút là *Approve Credit*, *Reject Credit* | Làm rõ | 3.2.3.2 dòng 2; BPMN thiếu nhánh này |
| 22 | `commitment_date` "Mặc định ngày hôm sau" | Odoo không tự điền. 81/81 báo giá trên `pl_moc` để trống. Chỉ đơn từ portal có ngày giao tự tính (trước 17:00 giao hôm sau) | Sai | 3.2.2.2 dòng 5 |
| 23 | Trạng thái đơn chỉ có Quotation, Sales Order, Cancelled | Thêm trường `pl_credit_state` (chờ duyệt, đã duyệt, từ chối) và `pl_credit_reason` | Thiếu | 3.2.2.2 |
| 24 | Khách nhận thiếu: sửa số lượng khi Validate, phần còn lại chở về | Chỉ làm được khi phiếu chưa Validate. Nếu soạn bằng `/scan` thì phiếu đã Done, phải dùng *Return* | Sai khi dùng `/scan` | 3.2.2.1 bước 9; 3.2.3.2 dòng 5; [quyết định 1](#1-thời-điểm-validate-phiếu-xuất) |
| 25 | Không có | Hạn mức chỉ cộng nợ đã có hóa đơn và đơn đang xét, chưa cộng đơn đã xác nhận mà chưa xuất hóa đơn. Chạy thử 25/12: khách có đơn `S00084` đã duyệt, đơn sau vẫn tính nợ hiện tại là 0. Bản sửa nằm ở nhánh `feature/security-reports`, chưa vào `main` | Thiếu | 3.2 (giới hạn); Kết luận 2 |

### Mục 3.3 Mua hàng và BPMN mua hàng

| # | Báo cáo, BPMN đang ghi | Hệ thống thật và bằng chứng | Mức | Sửa ở |
| --- | --- | --- | --- | --- |
| 26 | RFQ bổ sung "lên mức tối đa" | Odoo làm tròn xuống theo số thùng, không vượt Max. Chạy thử 25/12: cần 500, gợi ý 498 (bội số 6) | Làm rõ | 3.3.2.1 bước 1 |
| 27 | Không duyệt thì PO giữ ở To Approve | Giám đốc bấm *Cancel* trên đơn, hoặc để yên | Làm rõ | 3.3.3.2 dòng 4 |
| 28 | Không nhắc người duyệt tìm đơn ở đâu | Đơn chờ duyệt nằm ở *Purchase > Orders > Requests for Quotation*, bộ lọc *To Approve*. Menu *Purchase Orders* chỉ hiện đơn đã duyệt (điều kiện của menu là `purchase`, `done`) | Thiếu | 3.3.3.1 |

Các ý còn lại của 3.3 khớp: *Bill Control* theo số thực nhận (150/150 mã), hóa đơn, thanh toán, trả hàng. Kết quả chạy: [p2p_check.md](../p2p_check.md#kết-quả).

### Mục 3.4 Nhập kho và BPMN nhập kho

| # | Báo cáo, BPMN đang ghi | Hệ thống thật và bằng chứng | Mức | Sửa ở |
| --- | --- | --- | --- | --- |
| 29 | Kho bấm Validate sau khi quét bin | Với `/scan`, quét ô trước; nhận đủ thì phiếu tự hoàn tất. Chỉ khi nhận thiếu mới bấm *Hoàn tất phiếu* | Sai khi dùng `/scan` | 3.4.2.1 bước 4; BPMN |
| 30 | Odoo gợi ý bin, kho cất vào bin đó | Odoo có gợi ý trên dòng phiếu, nhưng trang `/scan` **không hiện** ô gợi ý và nhận bất kỳ ô nào. Chạy thử 25/12: gợi ý `A-01-1`, quét `B-01-1` vẫn nhận | Sai khi dùng `/scan` | 3.4.2.1 bước 3, 4; [quyết định 3](#3-ô-gợi-ý-và-hạn-dùng-khi-nhận-hàng) |
| 31 | "Ngày cảnh báo: ngày lô bắt đầu cận date" | Trên `pl_moc`, cả 377 lô có `alert_date` trùng `expiration_date`, vì *Alert Date* của sản phẩm để trống. Bộ lọc *Expiration Alerts* chỉ hiện lô **đã** hết hạn. Bản sửa 30 ngày nằm ở nhánh `feature/security-reports` | Sai so với dữ liệu | 3.4.2.2 dòng 5; 4.6 |
| 32 | BPMN v2 ghi phiếu `WH/IN` và app "Barcode" | Mã phiếu là `PL/IN/...`. App là *Barcodes* của OCA (`stock_barcodes`), không phải *Barcode* của Odoo Enterprise | Sai | BPMN nhập kho v2 |
| 33 | Có hai bản BPMN nhập kho | Chưa biết bản nào đang nằm trong báo cáo (sơ đồ là ảnh) | Làm rõ | [quyết định 8](#8-chọn-một-bản-bpmn-nhập-kho) |

### Mục 3.5 Xuất kho, điều phối và BPMN xuất kho

| # | Báo cáo, BPMN đang ghi | Hệ thống thật và bằng chứng | Mức | Sửa ở |
| --- | --- | --- | --- | --- |
| 34 | Điều phối "chọn các phiếu xuất và xe" | Chỉ chọn ngày giao, kho, hệ số đường, số điểm tối đa. Module tự lấy mọi phiếu Ready tới ngày đó và mọi xe đang dùng của kho (`custom_addons/pl_delivery_route/models/pl_delivery_plan.py:121,129`) | Sai | 3.5.2.1 bước 2; 3.5.2.2 dòng 9 |
| 35 | Xác nhận khi mọi phiếu đã xếp lên xe | Module không bắt buộc. Còn phiếu ở thẻ *Unassigned* vẫn *Confirm* được | Làm rõ | 3.5.2.1 bước 5 |
| 36 | Mỗi chuyến là một Batch Transfer gom phiếu của chuyến | Đúng lúc Confirm. Nhưng Validate lẻ một phiếu (kể cả qua `/scan`) thì Odoo gỡ phiếu đó khỏi batch; phiếu vẫn giữ chuyến và thứ tự điểm. Chạy thử 25/12: hai phiếu soạn trước của `BATCH/00001` mất `batch_id`, chỉ phiếu soạn cuối cùng còn; cả ba vẫn có `pl_trip_id` | Làm rõ | 3.5.2.1 bước 6 đến 8 |
| 37 | Không có vai điều phối trên hệ thống | `pl_moc` không có tài khoản điều phối. Mọi người có Inventory / User đều lập, sửa, xóa được kế hoạch giao (`custom_addons/pl_delivery_route/security/ir.model.access.csv`) | Thiếu | 3.5; [quyết định 5](#5-gộp-nhánh-featuresecurity-reports) |
| 38 | Quét sai lô thì không được xác nhận | Đúng. Thêm chi tiết: quét đúng thứ tự nhưng nhầm lô thì báo *Sai lô*, không ghi gì ([barcode.md](../barcode.md#kiểm-thử)) | Khớp | Không sửa |

### Mục 3.6 Kiểm kê và BPMN kiểm kê

| # | Báo cáo, BPMN đang ghi | Hệ thống thật và bằng chứng | Mức | Sửa ở |
| --- | --- | --- | --- | --- |
| 39 | Tạo và đóng "đợt kiểm kê" | Odoo 18 không có chứng từ đợt kiểm kê. *Physical Inventory* là danh sách tồn theo ô, lô; quản lý lọc theo dãy và có thể dùng *Request a Count* để giao người đếm, ngày đếm | Sai | 3.6.2.1 bước 1, 4; BPMN |
| 40 | Chỉ quản lý kho duyệt và Apply | Odoo **không chặn**. Chạy thử 25/12: chính `may_quet_kho` đếm rồi Apply được, tồn 174 xuống 171, sinh bút toán. Trang `/scan` không có nút Apply, nhưng tài khoản mở được *Physical Inventory* và nút *Apply* không giới hạn nhóm (`stock/views/stock_quant_views.xml:460` của Odoo) | Sai so với hệ thống | 3.6.2.1 bước 5; [quyết định 4](#4-ai-được-áp-chênh-lệch-kiểm-kê) |
| 41 | Lane "Quản lý kho" | `pl_moc` không có tài khoản quản lý kho hay thủ kho, chỉ có `admin` và `may_quet_kho` | Thiếu | 3.6; quyết định 5 |

Bút toán chênh lệch đúng như báo cáo: đếm thiếu ghi Nợ 13811 / Có 1560.

### Mục 3.7 Hóa đơn, thu tiền và BPMN thu tiền

| # | Báo cáo, BPMN đang ghi | Hệ thống thật và bằng chứng | Mức | Sửa ở |
| --- | --- | --- | --- | --- |
| 42 | Hóa đơn gửi cho khách | Không tự gửi. `pl_moc` chưa có mail server. Kế toán in PDF; khách portal tự tải PDF | Làm rõ | 3.7.2.1 bước 1 |
| 43 | Đơn mới của khách nợ quá hạn "bị cảnh báo khi lập" | Bị **giữ** khi NV bấm *Confirm* (giả thuyết 5) | Sai | 3.7.3.2 dòng 2 |
| 44 | Lane Kế toán | `pl_moc` chưa có tài khoản kế toán, chỉ `admin` làm được đủ các bước hóa đơn, thu tiền | Thiếu | 3.7; quyết định 5 |
| 45 | Nút *Register Payment* | Trên hóa đơn của Odoo 18, nút tên là *Pay*, mở hộp thoại thanh toán (`account/views/account_move_views.xml:738-759` của Odoo) | Làm rõ | 3.7.2.1; BPMN thu tiền; phần thanh toán NCC ở 3.3 |

Các ý khác khớp: hóa đơn theo số đã giao, ghi thanh toán xong thì *Paid* ngay (chạy thử 25/12, sổ *Cash*).

### Chương 4 và phần liên quan

| # | Báo cáo đang ghi | Hệ thống thật và bằng chứng | Mức | Sửa ở |
| --- | --- | --- | --- | --- |
| 46 | 4.1 gợi ý "triển khai lên VPS (nếu đã làm)" | Đã làm ngày 26/12/2026, xem [03](03_trien_khai.md#1-hạ-tầng) | Làm rõ | 4.1 |
| 47 | 4.2 gợi ý "nhiều bước nhập/xuất" | `pl_moc`: nhập 1 bước, xuất 1 bước. Có bật *Multi-Step Routes* nhưng không dùng | Làm rõ | 3.1.2, 4.2 |
| 48 | 2.2.3 gợi ý "Barcode (nếu có)" | Dùng module OCA `stock_barcodes`. App *Barcode* của Odoo chỉ có ở Enterprise | Làm rõ | 2.2.3 |
| 49 | 4.6 gợi ý "tỷ lệ giao đủ, độ chính xác tồn kho" | Odoo không có sẵn báo cáo cho hai chỉ số này, phải tự tính từ phiếu xuất và dòng kiểm kê | Làm rõ | 4.6, xem [05](05_du_lieu_bao_cao.md#chỉ-số-kho-vận) |
| 50 | 4.5, Bảng 4.1 còn trống | Có kịch bản ở [06_demo_va_anh.md](06_demo_va_anh.md) | Thiếu | 4.5 |
| 51 | Báo cáo không có mục bảo mật, phân quyền, backup | Có nội dung ở [04_bao_mat.md](04_bao_mat.md) | Thiếu | Thêm vào 4.1, 4.2 hoặc mục mới |

### Lưu ý về dữ liệu `pl_moc`

Vẫn đúng sau khi nâng cấp, vì nâng cấp không đổi dữ liệu nghiệp vụ.

- Ngày mốc của bộ dữ liệu là 29/10/2026. Tính tới 25/12/2026 có 7 lô đã hết hạn, là đúng 7 lô cận date và hết hạn của seed. Kịch bản "lô cận date" không còn xem được.
- `pl_moc` chưa có đơn mua, phiếu kho, hóa đơn bán hay kế hoạch giao nào. Mọi báo cáo bán hàng, công nợ trên đó đang trống.
- 81 báo giá đều thuộc `admin`. `nv_kinh_doanh` chỉ xem được đơn của mình nên không thấy báo giá nào trong số này.
- Bốn tài khoản `ke_toan`, `thu_kho`, `dieu_phoi`, `quan_ly_kho` mới tạo ngày 26/12/2026, phải đặt mật khẩu trên Odoo rồi mới đăng nhập được.

## Cần nhóm quyết định

Ngày 25/12/2026 nhóm đã chọn và làm xong trên nhánh `fix/warehouse-flow`: quyết định 1 (phương án B), 3 (phương án B, đủ cả ô gợi ý), 4 (phương án B) và 5 (phương án A, gộp vào nhánh này, nay đã vào `main`). Bốn quyết định còn lại cũng đã chốt cùng ngày:

| Quyết định | Đã chốt | Việc phải làm ở báo cáo, BPMN |
| --- | --- | --- |
| 2. Người duyệt đơn mua | **Giám đốc duyệt mọi PO** (phương án A). Hệ thống đã đúng: duyệt hai bước, ngưỡng 0 đ | Đổi lane "Quản lý mua hàng" thành "Giám đốc", bỏ gateway "Vượt mức phải duyệt?". Sửa 1.4, 3.1.3, 3.3 |
| 6. Dữ liệu demo, chụp ảnh | **Ảnh, demo và số liệu báo cáo dùng chung `pl_demo`, ngày mốc 28/12/2026** (phương án B) | Mọi số trong báo cáo lấy từ `pl_demo`, xem [06](06_demo_va_anh.md) |
| 7. VPS | Ngày 25/12 chốt không deploy. **Đổi ngày 26/12/2026: đã deploy lên Azure** (phương án B) | 4.1 ghi là đã triển khai, kèm địa chỉ web và ảnh lần deploy. Số liệu vẫn lấy từ `pl_demo` |
| 8. BPMN nhập kho | **Sửa BPMN theo hệ thống**, không sửa hệ thống theo BPMN | Sửa theo các dòng 3, 4, 29, 30, 32 |

Phần mô tả dưới đây giữ nguyên để nêu lý do.

### 1. Thời điểm Validate phiếu xuất

Đây là chỗ lệch lớn nhất: báo cáo và BPMN Validate sau khi khách nhận, còn `/scan` Validate ngay lúc soạn xong. Hệ quả khi giữ như hiện tại: tồn và giá vốn ghi sớm, kế toán có thể lập hóa đơn cho hàng chưa giao, portal báo khách "Đã giao" khi xe chưa chạy (`portal/backend/src/orders/order-status.ts`), khách nhận thiếu thì phải làm phiếu trả.

| Phương án | Ảnh hưởng |
| --- | --- |
| A. Giữ code, sửa báo cáo và BPMN | Không sửa code. Phải vẽ lại BPMN bán hàng, xuất kho. Bắt buộc lập tuyến trước rồi mới soạn. Khách nhận thiếu xử lý bằng *Return* |
| B. Sửa `/scan`: phiếu xuất chỉ ghi "đã soạn", Validate sau khi giao | Báo cáo và BPMN gần như giữ nguyên. Sửa một module và script kiểm tra của nó. Cần chọn ai bấm Validate khi xe về |
| C. Xuất 2 bước | Tách rõ soạn và giao, nhưng phải lập tuyến sau khi soạn, sửa nhiều chỗ ([bảng trên](#ảnh-hưởng-khi-đổi-luồng-xuất-giả-thuyết-2)) |

**Đề xuất: B.** Đúng nghiệp vụ giao hàng, ít phải sửa nhất trong ba cách. Nếu không còn thời gian sửa code thì chọn A và nêu trong phần hạn chế.

### 2. Người duyệt đơn mua

| Phương án | Ảnh hưởng |
| --- | --- |
| A. Đổi lane "Quản lý mua hàng" thành "Giám đốc", bỏ gateway "Vượt mức?" | Khớp hệ thống. Khớp cả khảo sát ở 1.4 (không có bộ phận mua hàng riêng). Vẽ lại một sơ đồ |
| B. Giữ BPMN, đặt ngưỡng tiền và đổi tài khoản duyệt | Phải chọn ngưỡng, sửa `setup_purchase.py`, tài liệu, chạy lại kiểm tra |

**Đề xuất: A.**

### 3. Ô gợi ý và hạn dùng khi nhận hàng

| Phương án | Ảnh hưởng |
| --- | --- |
| A. Giữ code, mô tả đúng: `/scan` dùng HSD tự tính; muốn ghi HSD in trên bao bì thì sửa trên phiếu nhập hoặc trên lô ở Odoo | Không sửa code. HSD sai thì FEFO sai, phải nêu là giới hạn |
| B. Thêm vào `/scan` bước nhập HSD, hiện ô gợi ý, cảnh báo dưới 70% | Đúng nghiệp vụ hơn, là trọng tâm kho của đề tài. Phải sửa module và script kiểm tra |

**Đề xuất: B nếu còn thời gian**, ưu tiên ô nhập HSD. Nếu không thì khi demo nhận hàng trên form Odoo để nhập HSD.

### 4. Ai được áp chênh lệch kiểm kê

| Phương án | Ảnh hưởng |
| --- | --- |
| A. Giữ Odoo chuẩn, ghi là quy định nội bộ | Không sửa code. Người đếm vẫn tự duyệt được, kiểm soát yếu |
| B. Chặn *Apply* với người không có Inventory / Administrator | Khớp BPMN. Thêm một đoạn code nhỏ. Cần có tài khoản quản lý kho |

**Đề xuất: B.**

### 5. Gộp nhánh `feature/security-reports`

Nhánh có: tài khoản `ke_toan`, `thu_kho`, `dieu_phoi`; quyền riêng cho điều phối; `auditlog`; mật khẩu tối thiểu 10 ký tự; báo cáo tuổi nợ; ngày cảnh báo 30 ngày; sửa công thức hạn mức.

| Phương án | Ảnh hưởng |
| --- | --- |
| A. Gộp vào `main` rồi dựng lại `pl_moc` | Đóng được các dòng 25, 31, 37, 41, 44 và giả thuyết 9. Phải cập nhật lại 03, 04, 05 trong thư mục này. README có thể xung đột |
| B. Không gộp | Báo cáo phải ghi các phần này là đề xuất. Các mục nhắc Aged Receivable phải bỏ |

**Đề xuất: A, làm trước khi chụp ảnh cho báo cáo.** Việc đầu tiên là đẩy nhánh lên GitHub vì hiện chỉ có một bản trên máy.

### 6. Dữ liệu để demo và chụp ảnh

| Phương án | Ảnh hưởng |
| --- | --- |
| A. Dựng lại `pl_moc` với ngày mốc là ngày demo | Lô cận date đúng thiết kế. Mất đơn và tài khoản tạo tay, phải chạy lại `setup_portal.py`. Số lô, số đơn đổi |
| B. Giữ `pl_moc`, demo trên bản riêng `pl_demo` (công cụ ở nhánh `feature/demo-flow`) | Không đụng database chính. Phải gộp nhánh đó trước |

**Đề xuất: B, và dựng bản demo từ seed có ngày mốc mới.**

### 7. Có deploy VPS trước khi nộp không

| Phương án | Ảnh hưởng |
| --- | --- |
| A. Không deploy, ghi là dự kiến | Không tốn chi phí. Demo trên máy nhóm |
| B. Deploy | Cần VPS, tên miền, bật `DEPLOY_ENABLED`. Phải theo dõi lần chạy đầu vì chưa từng chạy |

**Đề xuất: A**, trừ khi giảng viên yêu cầu hệ thống truy cập được từ Internet.

### 8. Chọn một bản BPMN nhập kho

| Phương án | Ảnh hưởng |
| --- | --- |
| A. Dùng bản v2, sửa theo các dòng 3, 4, 29, 30, 32 | Có mã bước `NK-01` đến `NK-06`, dễ tham chiếu trong bảng đặc tả. Lane tên "Thủ kho", khác "Kho" ở các sơ đồ còn lại |
| B. Dùng bản 1 | Tên lane đồng nhất với các sơ đồ khác, không có mã bước |

**Đề xuất: A**, đổi tên lane cho đồng nhất.
