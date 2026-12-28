# Kịch bản demo cuối kỳ: một ngày làm việc ở NPP Phan Lâm

Demo chạy trên database `pl_demo`, dựng từ `pl_moc` bằng `scripts/make_demo_db.py`. 13 bước, đúng thứ tự một ngày làm việc: mua hàng, bán hàng, kho vận, thu tiền. Mục tiêu bấm dưới 15 phút. Dữ liệu đã nạp sẵn nên người demo chỉ gõ một đơn hàng (bước 6) và vài mã quét.

Mọi "Kết quả phải thấy" đều có mã điều kiểm (`[1a]`, `[1b]`...). `scripts/check_demo.py` chạy tự động đủ 13 bước trên bản sao và kiểm đúng các mã đó (bảng đối chiếu ở cuối tài liệu).

Giao diện Odoo để tiếng Anh, nên tên menu và nút ghi bằng tiếng Anh như trên màn hình.

## 1. Chuẩn bị trước buổi demo

### Lệnh

| Khi nào | Lệnh | Ghi chú |
| --- | --- | --- |
| Mỗi terminal mới | `set -a; . ./.env; set +a` | Nạp `ODOO_PASSWORD` (admin) và `DEMO_PASSWORD` (mật khẩu chung của các tài khoản demo) |
| Đã làm sẵn | [Dựng `pl_demo` ngày mốc 28/12/2026](#dựng-pl_demo-ngày-mốc-28122026) | `pl_demo` và `pl_demo_clean` đang có là bản này. Ảnh và số liệu báo cáo lấy từ đây, nên **không dựng lại** trước khi nộp. Chỉ cần `reset_demo_db.py` |
| Ngay sau đó | `python3 scripts/check_demo.py` | Phải in `PASS: cả 13 bước demo đúng kết quả`. Script tự tạo và xóa `pl_demo_verify` |
| Trước mỗi lần demo hoặc quay | `python3 scripts/reset_demo_db.py` | Xóa `pl_demo`, nhân bản lại từ `pl_demo_clean` (khoảng 5 giây). Đăng nhập lại sau khi reset |
| Portal đọc `pl_demo` | Sửa `ODOO_DB=pl_demo` trong `portal/backend/.env`, rồi `docker compose up -d portal` | Container chỉ đọc `.env` khi tạo lại. Demo xong đổi về `pl_moc` và chạy lại lệnh |
| Quét bằng iPhone (tùy chọn) | `docker compose --profile phone up -d caddy` | Xem [barcode.md](barcode.md#quét-bằng-iphone). Trên laptop dùng thẳng `http://localhost:8069/scan` và nút *Gõ mã* |

`make_demo_db.py` không chạy lại khi `pl_demo` hoặc `pl_demo_clean` đã có, trừ khi thêm `--force`. Script không ghi gì vào `pl_moc`, không đụng `phanlam_seminar3`, `phanlam_seminar3_clean`.

### Dựng `pl_demo` ngày mốc 28/12/2026

Dữ liệu `pl_moc` theo ngày mốc 29/10/2026 nên không nhân bản thẳng. Dựng một database nguồn mới từ seed có ngày mốc 28/12/2026, rồi mới tạo `pl_demo`:

~~~bash
python3 scripts/gen_seed.py --ngay-moc 2026-12-28 --out seed_28
python3 scripts/rebuild_main_db.py --skip-swap --yes --dir seed_28
python3 scripts/setup_portal.py --db pl_moc_new
python3 scripts/portal_spike.py --db pl_moc_new --no-clone --tap-hoa KH0005 --khach-san KH0250 --quan-an KH0038
python3 scripts/make_demo_db.py --src pl_moc_new --dir seed_28 --ngay-giao 2026-12-28 --force
~~~

- `rebuild_main_db.py --skip-swap` chỉ đọc `pl_moc` để so, không ghi. Thư mục `seed_28` là file tạm, không đưa vào Git.
- `setup_portal.py` ghi `ODOO_DB=pl_moc_new` vào `portal/backend/.env`: sửa lại sau khi chạy.
- Bản cũ trên máy dựng đã đổi tên thành `pl_demo_old_20261218` và `pl_demo_clean_old_20261210`. Bản sao lưu của `pl_demo` mới: `backups/pl_demo_clean_20261226_001211`, máy khác khôi phục bằng `scripts/restore.sh`.
- `--ngay-giao` phải sau ngày chạy. Từ 28/12 trở đi muốn dựng lại thì chọn ngày mốc khác.

### Tài khoản

Mật khẩu các tài khoản nội bộ là `DEMO_PASSWORD` trong `.env` (chỉ áp dụng trên `pl_demo`). Mật khẩu khách portal nằm trong `portal/backend/.env` (khối `PORTAL_DEMO_*`, ngoài Git).

| Vai | Đăng nhập | Dùng ở bước |
| --- | --- | --- |
| NV mua hàng | `nv_mua_hang` | 1 |
| Giám đốc | `giam_doc` | 2 |
| Thủ kho | `may_quet_kho` trên `/scan`, `thu_kho` trên Odoo | 3, 10 |
| Kế toán | `ke_toan` | 4, 12, 13 |
| Khách (khách sạn Ngọc Hân) | `kh0250@portal-demo.test` trên portal `http://localhost:3000` | 5 |
| NV kinh doanh (NVKD) | `nv_kinh_doanh` | 5, 6, 7, 8 |
| Quản lý bán hàng | `ql_ban_hang` | 7 |
| Điều phối | `dieu_phoi` | 9, 11 |

`thu_kho`, `dieu_phoi`, `ke_toan` do `setup_roles.py` tạo; database nguồn chưa có thì `make_demo_db.py` tạo trên `pl_demo`.

### Tab mở sẵn

Mỗi trình duyệt giữ một phiên Odoo cho mỗi tên máy, và `localhost`, `127.0.0.1` tính là hai tên máy khác nhau. Mở sẵn 4 phiên để không phải đăng xuất giữa chừng:

| Cửa sổ | Địa chỉ | Đăng nhập | Tab mở sẵn |
| --- | --- | --- | --- |
| A. Chrome | `http://localhost:8069` | `nv_kinh_doanh` | Sales > Orders > Quotations |
| B. Chrome | `http://127.0.0.1:8069` | `nv_mua_hang` → `giam_doc` → `ke_toan` | Inventory > Operations > Procurement > Replenishment |
| C. Chrome ẩn danh | `http://localhost:8069` | `dieu_phoi` (bước 9) → `thu_kho` (bước 10) → `dieu_phoi` (bước 11), sau đó `ql_ban_hang` ở bước 7 | Inventory > Delivery Planning > Delivery Plans |
| D. Safari hoặc điện thoại | `http://localhost:8069/scan` (điện thoại: `https://<máy>.local:8443/scan`) | `may_quet_kho` | Màn hình 3 ô của `/scan` |
| E. Safari, tab thứ hai | `http://localhost:3000` | `kh0250@portal-demo.test` | Trang đặt hàng của portal |

Nếu chỉ có một trình duyệt thì đổi tài khoản bằng *Log out*: mỗi lần mất khoảng 15 giây, đã tính trong bảng thời gian.

### Dữ liệu đã nạp sẵn

Số chứng từ dưới đây đúng với `pl_demo` vừa reset và làm đúng thứ tự. Ngày tháng và số lô mới tính theo ngày chạy `make_demo_db.py` và ngày demo; giá trị trong bảng là bản `pl_demo` dùng cho báo cáo: ngày giao 28/12/2026, dựng ngày 26/12/2026.

| Dữ liệu | Giá trị |
| --- | --- |
| Đơn trong ngày | 80 đơn bán của seed đã xác nhận, giao 08:00 ngày 28/12/2026, phiếu xuất Ready (đơn `DB...-081` quá tải một xe, để nháp) |
| Mã mua hàng (bước 1-4) | `[NCC01-0054] Nước Mắm Nhỉ Cá Cơm 25° Đạm Chai Pet 500ml (6)`, mã vạch `2990000000545`, Min 450, dự báo 360, cần đặt 720 (120 thùng). 13 trong 15 mã nhóm A đang dưới Min |
| HSD in trên thùng nước mắm | Dòng *HSD in trên thùng khi nhận* của bảng tra cứu (15/11/2028) |
| Khách vượt hạn mức (bước 7) | Minimart Hồng Phúc `KH0018`, hạn mức 49.000.000 đ, nợ cũ `INV/2026/00001` (quá hạn) + `INV/2026/00002`, tổng 43.156.800 đ. Báo giá `S00084`: 20 thùng gạo ST25, 11.628.360 đ |
| Mã FEFO (bước 8) | `[NCC01-0064] Bột Nếp Meizan 400G (12)`, mã vạch `2990000000644`, cùng ô `A-06-2`, 3 lô: `L260616` còn 45,7% hạn dùng lúc giao (1 thùng), `L260907` 68,8% (1 thùng), `L261208` 94,4% (3 thùng) |
| Báo giá FEFO | `S00085` Tạp hóa Dượng Hai `KH0007` (mức 30%, trả ngay): 1 thùng bột nếp + 12 thùng Tea+. `S00086` Khách sạn Đại Lợi `KH0070` (mức 60%): 1 thùng bột nếp |
| Mã thiếu hàng (bước 11) | `[NCC02-0064] Tea+ Trà Ô Long Chanh Yuzu Chai nhựa 450x24`: chỉ còn 9 thùng, tạp hóa đặt 12 |
| Đơn NVKD gõ tay (bước 6) | Siêu thị mini Hoàng Long `KH0016` (15 ngày, mức 50%): 10 thùng `[NCC02-0002] Aquafina Chai nhựa 1500x12` (120 chai) |
| Đơn portal (bước 5) | Khách sạn Ngọc Hân `KH0250`: 5 thùng `[NCC01-0172] Nước Rửa Chén Power100 Tiết Kiệm Hương Trà Xanh Lô Hội 3.5KG (4)` (20 can) |

Năm khách trên có Salesperson là NV kinh doanh, nên đơn của họ (kể cả đơn từ portal) hiện trong danh sách của `nv_kinh_doanh`.

## 2. Kịch bản bấm

### A. Mua hàng

#### Bước 1. Quy tắc Min/Max sinh RFQ (1 phút)

- **Vai**: NV mua hàng, `nv_mua_hang` (cửa sổ B).
- **Menu**: Inventory > Operations > Procurement > Replenishment.
- **Thao tác**: tìm `NCC01-0054`, bấm **Order** (biểu tượng xe tải) ở dòng đó. Mở Purchase > Orders > Requests for Quotation, mở RFQ mới, bấm **Confirm Order**.
- **Kết quả phải thấy**:
  - Dòng `NCC01-0054`: Forecast 360 dưới Min 450, To Order 720 `[1a]`.
  - Bấm Order xong: 1 RFQ nháp `P00001` của Wilmar, 720 chai; To Order của dòng quy tắc về 0 `[1b]`.
  - Confirm Order xong: `P00001` ở trạng thái **To Approve**, chưa có nút Receipt `[1c]`.
- **Thuyết minh**: "Đơn trong ngày kéo tồn dự báo của 13 mã nhóm A xuống dưới Min. Màn hình Replenishment đề xuất đặt lên Max theo bội số thùng; NV mua chỉ bấm Order. NV mua không tự duyệt được: mọi PO đều chờ Giám đốc."

#### Bước 2. Giám đốc duyệt PO (30 giây)

- **Vai**: Giám đốc, `giam_doc` (cửa sổ B, đăng nhập lại).
- **Menu**: Purchase > Orders > Requests for Quotation, lọc *To Approve*.
- **Thao tác**: mở `P00001`, bấm **Approve Order**.
- **Kết quả phải thấy**: `P00001` thành **Purchase Order**, nút Receipt hiện 1 phiếu `PL/IN/00001` Ready `[2a]`.
- **Thuyết minh**: "Ngưỡng duyệt đặt 0 đồng: mọi PO, kể cả đơn nhỏ, đều qua Giám đốc."

#### Bước 3. Nhận hàng: quét lô, ghi HSD, cất vào ô kệ (1 phút 45 giây)

- **Vai**: Thủ kho, `may_quet_kho` trên `/scan` (cửa sổ D).
- **Menu**: `/scan` > **Nhận hàng** > `PL/IN/00001` (hoặc quét mã phiếu).
- **Thao tác**:
  1. Quét (hoặc *Gõ mã*) mã sản phẩm `2990000000545` trước: trang báo sai bước.
  2. Quét ô `A-03-2` → sản phẩm `2990000000545` → số lô `L` + ngày nhận dạng `yymmdd` (ví dụ `L261210`) → chọn HSD in trên thùng → nhập số lượng 720 → **Nhận**.
- **Kết quả phải thấy**:
  - Phiếu nhập gợi ý ô `A-03-2` thuộc Dãy A - Wilmar theo quy tắc cất hàng; quét sản phẩm trước ô bị từ chối `[3a]`.
  - Sau khi quét lô, trang đòi HSD in trên bao bì và số lượng, gợi ý 720; nhập đủ thì phiếu tự hoàn tất, `PL/IN/00001` Done `[3b]`.
  - Lô mới nằm ở `PL/Stock/Dãy A - Wilmar/A-03-2`, 720 chai `[3c]`.
  - Lô lưu đúng HSD trên nhãn, có Removal Date để FEFO dùng `[3d]`.
- **Thuyết minh**: "Quét theo thứ tự ô → sản phẩm → lô, quét sai bước bị chặn. Hàng đi thẳng vào ô kệ theo quy tắc cất hàng của dãy Wilmar. HSD là dữ liệu FEFO dùng ở bước xuất."

#### Bước 4. Hóa đơn NCC theo số thực nhận, trả tiền (1 phút 15 giây)

- **Vai**: Kế toán, `ke_toan` (cửa sổ B, đăng nhập lại).
- **Menu**: Purchase > Orders > Purchase Orders > `P00001`.
- **Thao tác**: **Create Bill**, Bill Date = hôm nay, **Confirm**. Bấm **Pay**, Journal = **Bank**, **Create Payment**.
- **Kết quả phải thấy**:
  - Hóa đơn `BILL/<năm>/<tháng>/0001` 720 chai, bằng số đã nhận; tiền hàng 22.752.000 đ (720 × giá mua) `[4a]`.
  - Sau khi trả: hóa đơn **Paid**, Amount Due 0 `[4b]`.
- **Thuyết minh**: "Bill Control = Received quantities: chỉ lập hóa đơn cho số đã nhận. Trả đủ một hóa đơn từ sổ Bank."

### B. Bán hàng

#### Bước 5. Khách đặt trên portal, NVKD duyệt (1 phút 30 giây)

- **Vai**: Khách sạn Ngọc Hân trên portal (cửa sổ E), rồi NVKD `nv_kinh_doanh` (cửa sổ A).
- **Menu**: portal `http://localhost:3000`; Odoo: Sales > Orders > Quotations, hoặc biểu tượng Activities (đồng hồ) > *Duyệt đơn từ portal*.
- **Thao tác**: khách tìm "Nước Rửa Chén Power100 Tiết Kiệm", đặt 20 can (5 thùng), gửi đơn. NVKD mở báo giá mới (Source = Portal), bấm **Confirm**. Quay lại portal, mở đơn.
- **Kết quả phải thấy**:
  - Portal báo đơn **Chờ duyệt**; Odoo có báo giá nháp, Source *Portal*, Salesperson *NV kinh doanh*, việc *Duyệt đơn từ portal* cho NVKD `[5a]`.
  - Sau Confirm: **Sales Order**, phiếu xuất Ready, lô giữ đều còn ít nhất 60% hạn dùng lúc giao; portal báo **Đang soạn hàng** `[5b]`.
- **Thuyết minh**: "Portal chỉ tạo báo giá, không tự xác nhận. NVKD duyệt trong Odoo, nên kiểm hạn mức, FEFO, lập tuyến đi đúng luồng như đơn thường."

#### Bước 6. NVKD nhập đơn minimart (1 phút)

- **Vai**: NVKD, `nv_kinh_doanh` (cửa sổ A).
- **Menu**: Sales > Orders > Quotations > **New**.
- **Thao tác**: Customer = *Siêu thị mini Hoàng Long*; dòng `NCC02-0002` Aquafina, Quantity 120; **Confirm**.
- **Kết quả phải thấy**: đơn thành **Sales Order** ngay, không có nhãn giữ công nợ; nút Delivery 1 phiếu Ready, lô giữ còn ít nhất 50% hạn dùng `[6a]`.
- **Thuyết minh**: "Khách trong hạn mức, không nợ quá hạn: xác nhận bình thường, kho giữ hàng ngay."

#### Bước 7. Ngoại lệ hạn mức nợ: giữ đơn, Quản lý duyệt (1 phút 15 giây)

- **Vai**: NVKD `nv_kinh_doanh` (cửa sổ A), rồi Quản lý bán hàng `ql_ban_hang` (cửa sổ C, đăng nhập lại).
- **Menu**: Sales > Orders > Quotations > `S00084`.
- **Thao tác**: NVKD bấm **Confirm**. Quản lý mở Activities > To-Do của `S00084`, bấm **Approve Credit**.
- **Kết quả phải thấy**:
  - Báo giá có cảnh báo vượt hạn mức. Bấm Confirm xong vẫn là **Quotation**, trạng thái **Pending Credit Approval**, chưa có phiếu xuất `[7a]`.
  - Lý do ghi cả vượt hạn mức (nợ hiện tại + đơn > 49.000.000 đ) và hóa đơn quá hạn `INV/2026/00001`; Quản lý bán hàng có việc To-Do `[7a]`.
  - Quản lý bấm Approve Credit: **Sales Order**, phiếu xuất Ready `[7b]`.
- **Thuyết minh**: "Không chặn cứng: NVKD vẫn nhận đơn, hệ thống giữ lại và giao việc cho Quản lý. Quản lý quyết, có ghi chatter để truy vết."

### C. Kho - vận

#### Bước 8. FEFO theo hạn dùng tối thiểu của khách (1 phút)

- **Vai**: NVKD, `nv_kinh_doanh` (cửa sổ A); xem lô bằng `thu_kho` (cửa sổ C).
- **Menu**: Sales > Orders > Quotations > `S00085`, `S00086`; Inventory > Products > Lots / Serial Numbers, tìm `NCC01-0064`.
- **Thao tác**: Confirm `S00085` (tạp hóa): hiện hộp **Not Enough Stock** vì Tea+ không đủ, bấm **Confirm Anyway**. Confirm `S00086` (khách sạn): đủ hàng, không hỏi. Mở Delivery của từng đơn, tab Operations, bấm biểu tượng chi tiết ở dòng bột nếp. Mở danh sách lô của bột nếp để thấy cột Remaining Shelf Life (%).
- **Kết quả phải thấy**:
  - Phiếu tạp hóa (mức 30%) giữ lô gần nhất `L260616` `[8a]`.
  - Phiếu khách sạn (mức 60%) bỏ qua `L260616` (chỉ còn khoảng 45%), giữ `L260907`, không lấy lô xa nhất `L261208` `[8b]`.
  - Hộp hỏi của `S00085`: Tea+ đặt 288, giao được 216, thiếu 72 chai (12, 9, 3 thùng); lịch sử đơn ghi lại đúng bảng này `[8c]`.
- **Thuyết minh**: "Vẫn là FEFO, hết hạn trước xuất trước, nhưng chỉ xét lô còn đủ hạn dùng tối thiểu của nhóm khách tính đến ngày giao. Lô cận date vẫn đi cho tạp hóa, không bị hủy. Tea+ thiếu 3 thùng thì hệ thống báo trước cho NVKD, không chặn: giao phần có, phần thiếu xem ở bước 11."

#### Bước 9. Lập tuyến 4 xe, mở Google Maps (1 phút 15 giây)

- **Vai**: Điều phối, `dieu_phoi` (cửa sổ C, đăng nhập lại).
- **Menu**: Inventory > Delivery Planning > Delivery Plans > **New**.
- **Thao tác**: Delivery Date = 28/12/2026, hoặc ngày giao portal báo ở bước 5 nếu muộn hơn; Warehouse = Kho Phan Lâm. **Compute Routes**. Tab Trips: bấm **Google Maps** ở từng xe. **Confirm**.
- **Kết quả phải thấy**:
  - 4 chuyến cho XE01, XE02 (1,5 tấn), XE03, XE04 (2,5 tấn), không xe nào vượt tải trọng `[9a]`.
  - 5 phiếu của kịch bản (portal, minimart, vượt hạn mức, tạp hóa, khách sạn) đều có trong chuyến `[9b]`.
  - Mỗi xe mở được link Google Maps chỉ đường, điểm đầu là Kho Phan Lâm (10.0274244, 105.7466991) `[9c]`.
  - Confirm xong: kế hoạch **Confirmed**, mỗi chuyến một Batch Transfer, phiếu xuất ghi xe và số thứ tự điểm `[9d]`.
- **Thuyết minh**: "Chỉ lấy phiếu xuất Ready có điểm đến là khách (phiếu trả nhà cung cấp không vào tuyến). Heuristic chia theo tải trọng và tối đa 25 điểm một xe, rồi sắp thứ tự điểm. Link Maps quá 9 điểm dừng thì chia đoạn."

#### Bước 10. Phiếu xếp hàng, ô nguồn, soạn hàng (1 phút 15 giây)

- **Vai**: Thủ kho, `thu_kho` (cửa sổ C, đăng nhập lại) và `may_quet_kho` trên `/scan` (cửa sổ D).
- **Menu**: Delivery Plans > kế hoạch vừa xác nhận > tab Trips > chuyến có Khách sạn Đại Lợi (XE04) > **Print**; Inventory > Operations > Jobs > Batch Transfers > batch của chuyến đó > tab **Detailed Operations**.
- **Thao tác**: in Loading Sheet. Ở batch, chỉ cột From (ô kệ) và Lot. Trên `/scan`: **Soạn hàng xuất** > phiếu của Khách sạn Đại Lợi (`PL/OUT/00085`). Quét ô `A-06-2` → sản phẩm `2990000000644` → cố ý quét lô `L260616` → quét lô `L260907`.
- **Kết quả phải thấy**:
  - Loading Sheet in ra PDF theo thứ tự xếp lên xe (điểm giao cuối xếp trước) `[10a]`.
  - Mọi dòng soạn hàng của các phiếu kịch bản lấy từ một ô kệ cụ thể, không phải `PL/Stock` chung `[10b]`.
  - `/scan` nhắc ô `A-06-2`, rồi nhắc lô `L260907`; quét `L260616` báo **Sai lô**, không ghi gì; quét `L260907` thì phiếu báo **đã soạn, chờ giao**. Trên Odoo phiếu vẫn Ready, Picking Status = Picked, tồn chưa trừ `[10c]`.
- **Portal**: lập tuyến ở bước 9 chưa đổi trạng thái khách thấy. Đơn portal ở bước 5 vẫn báo **Đang soạn hàng** vì phiếu của đơn đó không được soạn trong kịch bản; muốn cho xem **Đang giao** kèm xe và điểm giao thì soạn thêm phiếu này trên `/scan` rồi tải lại trang đơn.
- **Thuyết minh**: "Loading Sheet cho thứ tự xếp xe và lô; ô nguồn nằm ở Batch Transfer và trên máy quét. Máy quét không cho lấy nhầm lô cận date cho khách sạn."

#### Bước 11. Giao hàng, ngoại lệ thiếu hàng (1 phút)

- **Vai**: Điều phối, `dieu_phoi` (cửa sổ C, đăng nhập lại).
- **Menu**: Inventory > Operations > Transfers > Deliveries.
- **Thao tác**: mở phiếu khách sạn đã soạn (`PL/OUT/00085`), **Validate**. Mở phiếu minimart (`PL/OUT/00082`), **Validate**. Mở phiếu tạp hóa (`PL/OUT/00084`): dòng Tea+ chỉ giữ được 216/288, **Validate**, chọn **Create Backorder**.
- **Kết quả phải thấy**:
  - Phiếu khách sạn và minimart Done, không có backorder; tồn trừ lúc này. Thủ kho không Validate được phiếu giao khách `[11a]`.
  - Phiếu tạp hóa: Odoo hỏi backorder; Done với 1 thùng bột nếp + 9/12 thùng Tea+; backorder `PL/OUT/00086` còn 3 thùng Tea+ chờ hàng `[11b]`.
- **Thuyết minh**: "Soạn xong chưa trừ tồn. Xe về, điều phối ghi số khách thực nhận rồi mới Validate. Giao phần đang có, phần thiếu thành phiếu bổ sung, đơn bán vẫn theo dõi được số còn nợ khách."

### D. Thu tiền

#### Bước 12. Hóa đơn theo số lượng giao thực tế (45 giây)

- **Vai**: Kế toán, `ke_toan` (cửa sổ B).
- **Menu**: Sales > To Invoice > Orders to Invoice.
- **Thao tác**: mở `S00085` (tạp hóa) > **Create Invoice** > **Create Draft** > **Confirm**. Làm tương tự với đơn minimart ở bước 6.
- **Kết quả phải thấy**:
  - Hóa đơn tạp hóa lập theo số đã giao: bột nếp 12, Tea+ 216 (9 thùng), không phải 288 `[12a]`.
  - Hóa đơn minimart 120 chai Aquafina `[12b]`.
- **Thuyết minh**: "Invoicing Policy = Delivered quantities: hóa đơn theo số giao thực tế. 3 thùng còn lại sẽ lập hóa đơn khi backorder được giao."

#### Bước 13. Thu tiền mặt và ghi công nợ (45 giây)

- **Vai**: Kế toán, `ke_toan` (cửa sổ B).
- **Menu**: Invoicing > Customers > Invoices; Invoicing > Customers > Payments.
- **Thao tác**: hóa đơn tạp hóa > **Pay** > Journal = **Cash** > **Create Payment**. Mở Payments, lọc Journal Cash, ngày hôm nay. Mở hóa đơn minimart xem Due Date, Amount Due.
- **Kết quả phải thấy**:
  - Hóa đơn tạp hóa **Paid** `[13a]`.
  - Đối chiếu cuối ngày: tổng thu sổ Cash trong ngày bằng đúng hóa đơn tạp hóa (2.881.008 đ) `[13c]`.
  - Hóa đơn minimart **Not Paid**, Amount Due = tổng hóa đơn, Due Date = ngày hóa đơn + 15 ngày (điều khoản *15 ngày* của khách) `[13b]`.
- **Thuyết minh**: "Tài xế thu tiền mặt của khách trả ngay, cuối ngày kế toán ghi nhận vào sổ Cash và đối chiếu. Khách có điều khoản thì ghi công nợ, đến hạn theo điều khoản."

## 3. Thời gian

| Bước | Ước tính | Ghi chú |
| --- | --- | --- |
| 1 | 1:00 | |
| 2 | 0:30 | +0:15 nếu phải đăng xuất, đăng nhập |
| 3 | 1:45 | Dễ lố: gõ 4 mã và sửa HSD. Camera chậm thì dùng *Gõ mã* |
| 4 | 1:15 | |
| 5 | 1:30 | Dễ lố: tìm sản phẩm trên portal, chuyển cửa sổ |
| 6 | 1:00 | |
| 7 | 1:15 | +0:15 đổi sang `ql_ban_hang` |
| 8 | 1:00 | |
| 9 | 1:15 | Dễ lố nếu mở cả 4 link Maps: chỉ mở 1-2 link |
| 10 | 1:15 | Dễ lố: in PDF, mở batch, quét 4 mã |
| 11 | 1:00 | |
| 12 | 0:45 | |
| 13 | 0:45 | |
| **Tổng** | **14:30** | Cộng 4-6 lần đổi tài khoản nếu không mở sẵn cửa sổ: khoảng 16 phút |

Muốn chắc dưới 15 phút: mở sẵn 5 cửa sổ như mục 1, bỏ thao tác cố ý quét sai ở bước 3 và 10, chỉ mở một link Google Maps.

## 4. Nếu lỗi giữa chừng

| Tình huống | Làm gì |
| --- | --- |
| Bấm nhầm, dữ liệu lệch kịch bản | `python3 scripts/reset_demo_db.py` (5 giây), đăng nhập lại, làm lại từ bước đang dở. Các bước trước không cần làm lại nếu chỉ để trình bày phần sau, nhưng số chứng từ sẽ khác bảng trên |
| Odoo không vào được | `docker compose ps`; `docker compose logs --tail=100 odoo`. Không upgrade module hay restart lúc đang demo nếu chưa cần |
| Camera không đọc mã | Bấm *Gõ mã* trên `/scan`, gõ mã ở bảng dữ liệu |
| Portal không mở được, hoặc báo lỗi đăng nhập | Kiểm `ODOO_DB=pl_demo` trong `portal/backend/.env` và đã `docker compose up -d portal`. Không kịp sửa thì bỏ bước 5, nói portal đã được kiểm bằng `check_portal.py`. Các bước sau vẫn chạy, bước 9 có 4 phiếu kịch bản thay vì 5 |
| Bước 1 không thấy dòng `NCC01-0054` | Bỏ bộ lọc mặc định của Replenishment, tìm theo mã. Nếu To Order = 0 thì database chưa reset: reset |
| Bước 7 đơn không bị giữ | Đang đăng nhập nhầm `ql_ban_hang` hoặc admin (Quản lý tự xác nhận được). Đăng nhập `nv_kinh_doanh` |
| Bước 8 khách sạn lấy lô `L260616` | `pl_demo` dựng quá lâu trước buổi demo hoặc đơn bị sửa Delivery Date. Chạy lại `make_demo_db.py --force` |
| Bước 9 không đủ 4 xe hoặc thiếu phiếu | Delivery Date phải không sớm hơn ngày giao của đơn portal. Bấm Reset to Draft, sửa ngày, Compute Routes lại |
| Bước 11 không hỏi backorder | Phiếu tạp hóa đã được giữ đủ (dữ liệu khác bảng): xem lại số Tea+ đã giữ, reset nếu cần |
| Bước 12 báo "There is no invoiceable line" | Phiếu xuất chưa Validate: làm bước 11 trước |
| Cần cho xem kết quả cuối mà không kịp bấm | Trước buổi demo chạy `python3 scripts/check_demo.py --keep`, giữ `pl_demo_verify` có đủ chứng từ của 13 bước để mở xem; xóa sau buổi demo |

## 5. Đối chiếu "Kết quả phải thấy" với `check_demo.py`

Chạy `python3 scripts/check_demo.py`, cuối output có mục *Điều kiểm đã PASS* liệt kê từng mã.

| Bước | Mã | Kết quả phải thấy | Điều `check_demo.py` kiểm |
| --- | --- | --- | --- |
| 1 | 1a | `NCC01-0054` dưới Min, To Order 720 | Đọc quy tắc bằng `nv_mua_hang`: `qty_forecast < product_min_qty`, `qty_to_order > 0` |
| 1 | 1b | 1 RFQ nháp của Wilmar, quy tắc hết cần đặt | `action_replenish` bằng `nv_mua_hang`: đúng 1 `purchase.order` mới, `state = draft`, NCC Wilmar, 1 dòng `product_qty = qty_to_order`; sau đó `qty_to_order = 0` |
| 1 | 1c | `P00001` To Approve, chưa có phiếu nhập | `button_confirm` bằng `nv_mua_hang`: `state = to approve`, `picking_ids` rỗng |
| 2 | 2a | Purchase Order, 1 phiếu nhập Ready | `button_approve` bằng `giam_doc`: `state = purchase`, đúng 1 phiếu `assigned` |
| 3 | 3a | Gợi ý ô dãy A, quét sản phẩm trước ô bị chặn | `location_dest_id` của dòng nhập là ô con của dãy `PL-A`; `/scan/api/quet` mã sản phẩm trước ô trả lỗi |
| 3 | 3b | Đòi HSD và số lượng 720, nhập đủ thì tự Done | Qua API `/scan` bằng `may_quet_kho`: sau khi quét lô `nhap_so_luong = True`, `goi_y_sl = 720`, `han.nhap = True`; `so_luong` 720 kèm HSD trả `xong`, phiếu `done` |
| 3 | 3c | Lô ở ô `A-03-2`, 720 | `stock.quant` của lô mới đúng ô và số lượng |
| 3 | 3d | Lô lưu đúng HSD trên nhãn | `expiration_date` của lô = HSD nhãn, có `removal_date` |
| 4 | 4a | Hóa đơn NCC = số đã nhận | `action_create_invoice` bằng `ke_toan`, post: `in_invoice` posted, số lượng = `qty_received` = 720, `amount_untaxed` = 720 × đơn giá |
| 4 | 4b | Paid từ sổ Bank | `account.payment.register` sổ bank: `payment_state` paid (hoặc in_payment), `amount_residual = 0` |
| 5 | 5a | Portal Chờ duyệt; báo giá nháp, Source Portal, việc cho NVKD | API portal (`POST /api/orders`) trả 201, nhãn *Chờ duyệt*; `sale.order` draft, `origin = Portal`, `user_id` = NV kinh doanh, có `mail.activity` *Duyệt đơn từ portal* của NV kinh doanh |
| 5 | 5b | Sales Order, phiếu Ready, lô ≥ 60%, portal Đang soạn hàng | `action_confirm` bằng `nv_kinh_doanh`: `state = sale`, phiếu `assigned`, mọi lô giữ còn ≥ 60% lúc giao; `GET /api/orders/:id` nhãn *Đang soạn hàng* |
| 6 | 6a | Sales Order ngay, không giữ, phiếu Ready, lô ≥ 50% | `nv_kinh_doanh` tạo và confirm: `state = sale`, `pl_credit_state = none`, phiếu `assigned`, lô ≥ 50% |
| 7 | 7a | Cảnh báo; vẫn Quotation, Pending Credit Approval, chưa có phiếu; lý do vượt hạn mức + hóa đơn quá hạn; To-Do cho Quản lý | `partner_credit_warning` khác rỗng; sau `action_confirm` bằng `nv_kinh_doanh`: `state` draft/sent, `pl_credit_state = pending`, `picking_ids` rỗng; `pl_credit_reason` chứa "Exceeds credit limit" và `INV/2026/00001`; có activity `pl_credit_hold` của Quản lý bán hàng |
| 7 | 7b | Approve Credit → Sales Order, phiếu Ready | `action_pl_credit_approve` bằng `ql_ban_hang`: `state = sale`, `pl_credit_state = approved`, phiếu `assigned` |
| 8 | 8a | Tạp hóa giữ `L260616` | Lô trên dòng giữ bột nếp của phiếu tạp hóa đúng bằng lô gần nhất |
| 8 | 8b | Khách sạn giữ `L260907`, bỏ `L260616`, không lấy `L261208` | Lô trên dòng giữ bột nếp của phiếu khách sạn đúng bằng lô thứ hai |
| 8 | 8c | Chỉ đơn tạp hóa bị hỏi: Tea+ đặt 288, giao được 216, thiếu 72 | `action_pl_confirm` bằng `nv_kinh_doanh` trả hộp `pl.sale.shortage.confirm` với đúng ba số cho đơn tạp hóa, rồi `action_confirm_anyway`; đơn khách sạn xác nhận ngay |
| 9 | 9a | 4 chuyến, 4 xe, không quá tải | `action_compute_routes` bằng `dieu_phoi`: 4 `pl.delivery.trip`, 4 xe khác nhau, `weight ≤ capacity_kg` |
| 9 | 9b | 5 phiếu kịch bản có trong chuyến | Mọi phiếu kịch bản nằm trong `picking_ids` của một `pl.delivery.stop` |
| 9 | 9c | Link Maps mỗi xe, xuất phát từ kho | `maps_url` bắt đầu `https://www.google.com/maps/dir/?api=1&` và chứa tọa độ kho |
| 9 | 9d | Confirmed, batch mỗi chuyến, phiếu có xe và số điểm | `action_confirm`: `state = confirmed`, mỗi chuyến có `batch_id`; phiếu có `pl_trip_id`, `pl_stop_sequence`, `batch_id` |
| 10 | 10a | Loading Sheet in ra PDF | `thu_kho` đăng nhập web, tải `/report/pdf/pl_delivery_route.report_loading_sheet/<chuyến>`: nội dung PDF |
| 10 | 10b | Dòng soạn hàng lấy từ ô kệ cụ thể | `location_id` của mọi dòng giữ hàng là ô lá dưới `PL/Stock`, không phải `PL/Stock` |
| 10 | 10c | `/scan` nhắc ô `A-06-2`, lô `L260907`; nhầm `L260616` báo Sai lô; đúng lô thì đã soạn | API `/scan` bằng `may_quet_kho`: `buoc.can` lần lượt là ô và lô; quét lô gần nhất có "Sai lô"; quét đúng trả `xong`, `da_soan`, phiếu vẫn `assigned` |
| 11 | 11a | Khách sạn, minimart Done, không backorder; thủ kho bị chặn | `button_validate` bằng `thu_kho` báo lỗi quyền; bằng `dieu_phoi`: không hỏi backorder, `done`, không có phiếu con |
| 11 | 11b | Tạp hóa hỏi backorder, giao 1 + 9/12 thùng, backorder còn 3 thùng Tea+ | Validate bằng `dieu_phoi` trả hộp thoại backorder, chọn Create Backorder: phiếu `done`, số giao bột nếp 12, Tea+ 216; đúng 1 backorder mở còn 72 Tea+ |
| 12 | 12a | Hóa đơn tạp hóa theo số giao, Tea+ 9 thùng | Create Invoice (*Regular invoice*) bằng `ke_toan`, post: mỗi dòng số lượng = `qty_delivered`; dòng Tea+ = 216 |
| 12 | 12b | Hóa đơn minimart 120 chai | Như 12a cho đơn minimart |
| 13 | 13a | Tạp hóa Paid bằng tiền mặt | `account.payment.register` sổ cash bằng `ke_toan`: `payment_state = paid`, `amount_residual = 0` |
| 13 | 13b | Minimart còn nợ đủ, đến hạn + 15 ngày | `payment_state = not_paid`, `amount_residual = amount_total`, `invoice_date_due` = `invoice_date` + 15 ngày của điều khoản *15 ngày* |
| 13 | 13c | Tổng thu sổ Cash trong ngày = hóa đơn tạp hóa | Tổng `account.payment` inbound của sổ cash ngày hôm nay = `amount_total` hóa đơn tạp hóa |

Bước 5 tự SKIP (không tính FAIL) khi máy thiếu `portal/backend/.env`, thiếu node/npm hoặc `node_modules`, API không build hay không chạy được, hoặc chạy với `--skip-portal`; lý do in ở bảng tóm tắt.
