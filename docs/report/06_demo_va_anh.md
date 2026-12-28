# Kịch bản demo và danh sách ảnh

**Ảnh, demo và số liệu báo cáo dùng chung một database: `pl_demo`, ngày mốc (ngày giao) 28/12/2026, dựng ngày 26/12/2026.** Không lấy số từ `pl_moc`.

## 1. Chuẩn bị

Dùng cho: 4.5.

- `pl_demo` dựng từ nhánh `fix/warehouse-flow` (đã vào `main`), có 80 đơn giao 28/12, đủ tài khoản. Cách dựng: [demo_script.md](../demo_script.md#dựng-pl_demo-ngày-mốc-28122026).
- Trước mỗi lần demo chạy `python3 scripts/reset_demo_db.py` để `pl_demo` về lại bản sạch.
- Mỗi vai trò dùng đúng tài khoản của mình, không dùng `admin`. Mật khẩu là `DEMO_PASSWORD` trong `.env`, không đưa vào ảnh hay báo cáo.
- Kho dùng `may_quet_kho`, mở `/scan`. Không có camera thì bấm *Gõ mã*.
- Khi quét bằng camera, để nhãn trên **nền sáng**: bộ đọc mã của Odoo (ZXing 0.20) không đọc được Code 128 nếu bên trái nhãn có vùng tối.
- Lời thuyết minh từng bước: [demo_script.md](../demo_script.md). `scripts/check_demo.py` chạy tự động 13 bước trên bản sao: PASS.

## Kịch bản đầu – cuối

Dùng cho: Bảng 4.1.

**Đã bấm trọn ngày 26/12/2026** trên trình duyệt, với bản sao của `pl_demo`, đúng tài khoản từng vai trò. Cột kết quả là số thật của lần chạy đó, cũng là số trong ảnh.

| # | Ai | Thao tác | Kết quả | Ảnh |
| --- | --- | --- | --- | --- |
| 1 | `nv_mua_hang` | *Replenishment*, tìm `NCC01-0054`, *Order*. Mở RFQ, *Confirm Order* | Tồn dự báo 360, dưới Min 450, gợi ý 720 chai. `P00001` 24.572.160 đ, *To Approve* | MH-1, MH-2 |
| 2 | `giam_doc` | Lọc *To Approve*, *Approve Order* | *Purchase Order*, có `PL/IN/00001` | MH-6, MH-3 |
| 3 | `may_quet_kho` | *Nhận hàng*. Quét sản phẩm trước, quét nhầm ô `A-05-1`, rồi quét `A-03-2`, sản phẩm, lô `L261226`. Thử HSD 15/01/2028, sửa thành 15/11/2028, nhận 720 | Trang gợi ý ô `A-03-2`. Quét sai bước bị từ chối. Ô `A-05-1` bị báo khác gợi ý. HSD 15/01/2028 bị cảnh báo còn 53%. Sửa HSD thì phiếu hoàn tất | NK-1 đến NK-10 |
| 4 | `ke_toan` | Trên `P00001`: *Create Bill*, ngày hóa đơn, *Confirm* | `BILL/2026/12/0001` 24.572.160 đ, đến hạn 25/01/2027 | MH-4 |
| 5 | Khách sạn Ngọc Hân, `nv_kinh_doanh` | Portal: đặt 20 can nước rửa chén, gửi đơn. NVKD *Confirm* | `S00087` 2.719.440 đ: Chờ duyệt, rồi Đang soạn hàng | TK-3, TK-8, TK-9, BH-6, TK-10 |
| 6 | `nv_kinh_doanh` | Tạo đơn 120 chai Aquafina cho `KH0016`. *Confirm* | `S00088` 1.659.398 đ, *Sales Order* ngay | BH-1, BH-2 |
| 7 | `nv_kinh_doanh`, `ql_ban_hang` | *Confirm* `S00084`. Quản lý *Approve Credit* | Bị giữ: nợ 43.156.800 + đơn 11.628.360 = 54.785.160 đ, vượt hạn mức 49.000.000 đ là 5.785.160 đ, và có hóa đơn quá hạn. Duyệt thì thành *Sales Order* | BH-3, BH-4, BH-5 |
| 8 | `nv_kinh_doanh` | *Confirm* `S00085` (tạp hóa, mức 30%) và `S00086` (khách sạn, mức 60%), cùng mua bột nếp. Từ 29/12, `S00085` hiện hộp *Not Enough Stock* (Tea+ thiếu 72), bấm *Confirm Anyway* | Tạp hóa giữ lô `L260616` (còn 45,7% lúc giao). Khách sạn bỏ qua lô đó, giữ `L260907` (68,8%) | XK-1, XK-2, XK-12 |
| 9 | `dieu_phoi` | *Delivery Plans*, ngày 28/12, *Compute Routes*, *Confirm* | `DP/2026/0001`: 4 xe, 84 điểm, 6.869,8 kg, 61,0 km, tải 81% đến 96%, mỗi chuyến một batch | XK-3, XK-13, XK-4, XK-14, XK-6 |
| 10 | `may_quet_kho` | Soạn `PL/OUT/00085` của khách sạn, quét thử lô `L260616`. Soạn `PL/OUT/00084` của tạp hóa, thiếu hàng | Báo *Sai lô*. Quét đúng thì "đã soạn", **tồn bột nếp vẫn 60**. Phiếu tạp hóa ghi *Soạn thiếu* | XK-15, XK-7, XK-16, XK-17, XK-8, XK-9 |
| 11 | `thu_kho`, `dieu_phoi` | Thủ kho thử *Validate*. Điều phối sửa số khách sạn nhận 12 thành 10, *Validate*, *No Backorder*. *Validate* phiếu tạp hóa, *Create Backorder* | Thủ kho bị từ chối. **Tồn bột nếp còn 50**. Tạp hóa nhận 216/288 lon Tea+, 72 lon sang `PL/OUT/00086` | XK-11, XK-10, XK-20, XK-18, XK-19 |
| 12 | `ke_toan` | *Create Invoice*, *Confirm* cho 4 đơn. Hóa đơn tạp hóa: *Pay*, sổ *Cash* | `INV/2026/00003` 2.881.008 đ *Paid*; `00004` 1.659.398 đ; `00005` 106.920 đ, tính theo 10 gói; `00006` 2.719.440 đ | TT-1, TT-2, TT-6, TT-3, TT-5, TT-4, TK-4 |
| 13 | `may_quet_kho`, `thu_kho`, `quan_ly_kho` | *Kiểm kê* lô `L261226`: đếm 718. Quản lý kho *Apply* | Đếm xong tồn vẫn 720. Thủ kho không có nút *Apply*. Apply xong còn 718, Nợ 13811 / Có 1560: 63.200 đ | KK-1, KK-4, KK-2, KK-5, KK-3 |
| 14 | `quan_ly_kho` | *Moves History*, tìm lô `L261226` | Lô nhận từ NCC qua `PL/IN/00001`, rồi giảm 2 do kiểm kê | TK-5 |

Hai ca phụ, chạy sau kịch bản chính: đơn `S00081` nặng 3.019,8 kg vào thẻ *Unassigned* (XK-5); `P00002` giao 168/240, 72 gói sang `PL/IN/00003` (MH-5).

**Khác với demo trực tiếp**: `check_demo.py` và [demo_script.md](../demo_script.md) cho khách sạn nhận đủ 12 gói. Ở đây sửa thành 10 để có ảnh khách nhận thiếu.

## 2. Danh sách ảnh

Dùng cho: các mục Minh họa 3.2.3 đến 3.7.3, chương 4. Ảnh nằm ở `report/anh/<mã>.png`, ngoài repo. Mã là mã tạm, khi chèn vào Word thì đánh số theo mục.

- Giao diện Odoo tiếng Anh. `/scan` và portal chỉ có tiếng Việt, vì nhóm viết riêng cho người Việt dùng.
- Ngày trên Odoo theo kiểu Mỹ, tháng trước ngày sau: `12/28/2026` là 28/12/2026.
- Ảnh máy tính chèn rộng 14,5 cm. Ảnh điện thoại chèn rộng khoảng 6 cm, hoặc ghép 2 đến 3 ảnh một hàng.
- Ảnh `/scan` chụp bằng trình duyệt ở cỡ màn hình điện thoại. Khung camera nhận ảnh nhãn mã vạch dựng sẵn, và trang tự đọc nhãn đó. Đây **không phải** ảnh chụp từ iPhone, nên ghi "giao diện trên cỡ màn hình điện thoại".
- XK-4 là trang Google Maps, khi dùng ghi nguồn "Google Maps".

### Cấu hình (3.1.2, 4.2)

| Mã | Tài khoản | Màn hình, dữ liệu | Caption | Dùng ở mục | Chèn rộng |
| --- | --- | --- | --- | --- | --- |
| CH-1 | `quan_ly_kho` | Danh sách ô kệ, lọc `A-03` | Ô kệ của dãy A trên Odoo | 3.1.2 | 14,5 cm |
| CH-2 | `quan_ly_kho` | *Putaway Rules*, lọc nước mắm | Quy tắc cất hàng theo dãy của nhà cung cấp | 2.3.3, 4.2 | 14,5 cm |
| CH-3 | `quan_ly_kho` | Nhóm hàng, *Force Removal Strategy* | Cấu hình chiến lược xuất kho FEFO cho nhóm hàng | 2.3.1, 4.2 | 14,5 cm |
| CH-4 | `quan_ly_kho` | Sản phẩm `NCC01-0054`, thẻ *Inventory* | Cấu hình hạn dùng, ngày cảnh báo và quy cách thùng | 1.6, 4.2 | 14,5 cm |
| CH-5 | `admin` | *Purchase > Settings* | Bật duyệt đơn mua với ngưỡng 0 đồng | 3.3, 4.2 | 14,5 cm |
| CH-6 | `admin` | Khách `KH0016`, thẻ *Sales & Purchase* | Điều khoản, bảng giá và hạn dùng tối thiểu của khách | 1.6, 4.2 | 14,5 cm |
| CH-7 | `admin` | Khách `KH0016`, thẻ *Invoicing* | Hạn mức công nợ của khách | 3.2, 4.2 | 14,5 cm |
| CH-8 | `admin` | *Delivery Vehicles* | Danh sách xe và tải trọng | 1.6, 4.2 | 14,5 cm |
| CH-9 | `admin` | *Users* | Tài khoản theo vai trò | 4.2 | 14,5 cm |
| CH-10 | `admin` | *Audit > Rules* | Sáu loại dữ liệu được ghi nhật ký thay đổi | 4.2 | 14,5 cm |
| CH-11 | `admin` | *General Settings*, độ dài mật khẩu | Mật khẩu tối thiểu 10 ký tự | 4.2 | 14,5 cm |
| CH-12 | `quan_ly_kho` | *Barcode options* của phiếu nhập | Cấu hình thứ tự quét khi nhận hàng | 2.3.2, 4.2 | 14,5 cm |
| CH-13 | `admin` | *Pricelists* | Bảng giá theo nhóm khách | 1.6, 4.2 | 14,5 cm |

### Bán hàng (3.2.3)

| Mã | Tài khoản | Màn hình, dữ liệu | Caption | Dùng ở mục | Chèn rộng |
| --- | --- | --- | --- | --- | --- |
| BH-1 | `nv_kinh_doanh` | `S00088` trước *Confirm* | Báo giá cho khách minimart | 3.2.3.1 | 14,5 cm |
| BH-2 | `nv_kinh_doanh` | `S00088` sau *Confirm* | Đơn bán đã xác nhận | 3.2.3.1 | 14,5 cm |
| BH-3 | `nv_kinh_doanh` | `S00084` sau khi bấm *Confirm* | Đơn vượt hạn mức và có nợ quá hạn được giữ chờ duyệt | 3.2.3.2 | 14,5 cm |
| BH-4 | `ql_ban_hang` | `S00084`, nút *Approve Credit*, *Reject Credit* | Quản lý bán hàng xét đơn vượt hạn mức | 3.2.3.2 | 14,5 cm |
| BH-5 | `ql_ban_hang` | Lịch sử của `S00084` sau khi duyệt | Hệ thống ghi người duyệt và lý do giữ đơn | 3.2.3.2 | 14,5 cm |
| BH-6 | `nv_kinh_doanh` | `S00087`, đơn từ portal | Đơn khách đặt trên portal, chờ nhân viên kinh doanh xác nhận | 3.2.3.1 | 14,5 cm |

### Mua hàng (3.3.3)

| Mã | Tài khoản | Màn hình, dữ liệu | Caption | Dùng ở mục | Chèn rộng |
| --- | --- | --- | --- | --- | --- |
| MH-1 | `nv_mua_hang` | *Replenishment*, hàng Wilmar | Gợi ý đặt hàng theo mức tồn Min/Max | 3.3.3.1 | 14,5 cm |
| MH-2 | `nv_mua_hang` | `P00001` sau *Confirm Order* | Đơn mua chờ Giám đốc duyệt | 3.3.3.1 | 14,5 cm |
| MH-3 | `giam_doc` | `P00001`, nút *Approve Order* | Giám đốc duyệt đơn mua | 3.3.3.1 | 14,5 cm |
| MH-4 | `ke_toan` | `BILL/2026/12/0001` | Hóa đơn nhà cung cấp lập theo số lượng thực nhận | 3.3.3.1 | 14,5 cm |
| MH-5 | `thu_kho` | `PL/IN/00003`, *Back Order of* `PL/IN/00002` | Nhà cung cấp giao thiếu, hệ thống tạo phiếu bổ sung | 3.3.3.2 | 14,5 cm |
| MH-6 | `giam_doc` | Danh sách RFQ, lọc *To Approve* | Danh sách đơn mua chờ Giám đốc duyệt | 3.3.3.1 | 14,5 cm |

### Nhập kho (3.4.3)

| Mã | Tài khoản | Màn hình, dữ liệu | Caption | Dùng ở mục | Chèn rộng |
| --- | --- | --- | --- | --- | --- |
| NK-1 | `may_quet_kho` | `/scan`, màn hình đầu | Trang quét kho trên điện thoại | 3.4.3.1 | 6 cm |
| NK-2 | `may_quet_kho` | Quét sản phẩm khi đang chờ ô kệ | Hệ thống từ chối mã quét sai bước | 3.4.3.2 | 6 cm |
| NK-3 | `may_quet_kho` | Nhập HSD, số lượng 720 | Nhập hạn dùng in trên bao bì và số lượng nhận | 3.4.3.1 | 6 cm |
| NK-4 | `thu_kho` | Chi tiết `PL/IN/00001` trên Odoo | Odoo điền sẵn ô cất hàng theo quy tắc putaway | 3.4.3.1 | 14,5 cm |
| NK-5 | `thu_kho` | Lô vừa nhận, thẻ *Dates* | Thông tin lô và hạn sử dụng | 3.4.3.1 | 14,5 cm |
| NK-6 | `may_quet_kho` | HSD 15/01/2028 | Hệ thống cảnh báo lô còn dưới 70% hạn dùng | 3.4.3.2 | 6 cm |
| NK-7 | `may_quet_kho` | Mở `PL/IN/00001`, chưa quét ô | Trang quét gợi ý ô cất hàng | 3.4.3.1 | 6 cm |
| NK-8 | `may_quet_kho` | Quét `A-05-1` thay vì `A-03-2` | Hệ thống báo ô vừa quét khác ô gợi ý | 3.4.3.2 | 6 cm |
| NK-9 | `may_quet_kho` | Quét `A-03-2` | Quét đúng ô gợi ý, chuyển sang bước quét sản phẩm | 3.4.3.1 | 6 cm |
| NK-10 | `may_quet_kho` | Sau khi nhận đủ | Phiếu nhập tự hoàn tất khi nhận đủ hàng | 3.4.3.1 | 6 cm |

### Xuất kho, giao hàng (3.5.3)

| Mã | Tài khoản | Màn hình, dữ liệu | Caption | Dùng ở mục | Chèn rộng |
| --- | --- | --- | --- | --- | --- |
| XK-1 | `dieu_phoi` | Chi tiết `PL/OUT/00084`, lô `L260616` | Khách tạp hóa được giữ lô hết hạn sớm nhất | 2.3.1, 3.5.3.1 | 14,5 cm |
| XK-2 | `dieu_phoi` | Chi tiết `PL/OUT/00085`, lô `L260907` | Khách sạn được giữ lô còn đủ 60% hạn dùng | 2.3.1, 3.5.3.1 | 14,5 cm |
| XK-3 | `dieu_phoi` | `DP/2026/0001`, thẻ *Trips* | Kết quả chia tuyến cho bốn xe | 2.3.4, 3.5.3.1 | 14,5 cm |
| XK-4 | `dieu_phoi` | Google Maps, chặng đầu của XE02 | Tuyến đường của một chuyến giao trên Google Maps | 2.3.4, 3.5.3.1 | 14,5 cm |
| XK-5 | `dieu_phoi` | `DP/2026/0002`, thẻ *Unassigned* | Phiếu nặng hơn tải trọng xe lớn nhất | 3.5.3.2 | 14,5 cm |
| XK-6 | `dieu_phoi` | PDF *Loading Sheet* của XE04, trang 1 | Phiếu xếp hàng lên xe | 3.5.3.1 | 14,5 cm |
| XK-7 | `may_quet_kho` | Quét `L260616` cho khách sạn | Hệ thống từ chối lô không đúng | 3.5.3.2 | 6 cm |
| XK-8 | `may_quet_kho` | Danh sách, nhãn *Soạn thiếu* | Phiếu soạn thiếu được đánh dấu | 3.5.3.2 | 6 cm |
| XK-9 | `dieu_phoi` | `PL/OUT/00085`, *Picking Status* = *Picked* | Hàng đã soạn, phiếu vẫn chờ giao | 3.5.3.1 | 14,5 cm |
| XK-10 | `dieu_phoi` | `PL/OUT/00085`, *Quantity* 12 sửa thành 10 | Điều phối ghi số lượng khách thực nhận | 3.5.3.2 | 14,5 cm |
| XK-11 | `thu_kho` | Bấm *Validate* `PL/OUT/00085` | Thủ kho không được xác nhận giao hàng | 3.5.3.2 | 14,5 cm |
| XK-12 | `dieu_phoi` | Danh sách lô của `NCC01-0064` | Hạn dùng còn lại của ba lô cùng một mã hàng | 2.3.1, 3.5.3.1 | 14,5 cm |
| XK-13 | `dieu_phoi` | Chuyến `DP/2026/0001 / XE04` | Chi tiết một chuyến giao | 3.5.3.1 | 14,5 cm |
| XK-14 | `thu_kho` | `BATCH/00004`, *Detailed Operations* | Danh sách hàng cần soạn của một chuyến, theo ô kệ | 3.5.3.1 | 14,5 cm |
| XK-15 | `may_quet_kho` | Mở `PL/OUT/00085` | Trang quét nhắc ô kệ cần lấy hàng | 3.5.3.1 | 6 cm |
| XK-16 | `may_quet_kho` | Quét `L260907` | Quét đúng lô, phiếu được ghi đã soạn | 3.5.3.1 | 6 cm |
| XK-17 | `may_quet_kho` | `PL/OUT/00084`, *Kết thúc soạn* | Xác nhận kết thúc khi chưa lấy đủ hàng | 3.5.3.2 | 6 cm |
| XK-18 | `dieu_phoi` | `PL/OUT/00085` sau *Validate* | Phiếu giao hoàn tất theo số khách nhận | 3.5.3.1 | 14,5 cm |
| XK-19 | `dieu_phoi` | `PL/OUT/00086`, *Back Order of* `PL/OUT/00084` | Phần giao thiếu được chuyển sang phiếu bổ sung | 3.5.3.2 | 14,5 cm |
| XK-20 | `dieu_phoi` | Hộp thoại *Create Backorder?* | Hệ thống hỏi cách xử lý phần khách không nhận | 3.5.3.2 | 14,5 cm |

### Kiểm kê (3.6.3)

| Mã | Tài khoản | Màn hình, dữ liệu | Caption | Dùng ở mục | Chèn rộng |
| --- | --- | --- | --- | --- | --- |
| KK-1 | `may_quet_kho` | `/scan` > *Kiểm kê*, đếm 718 | Nhập số đếm bằng điện thoại | 3.6.3.1 | 6 cm |
| KK-2 | `quan_ly_kho` | *Physical Inventory*, lệch -2, nút *Apply* | Chênh lệch giữa số đếm và số trên hệ thống | 3.6.3.1 | 14,5 cm |
| KK-3 | `ke_toan` | Bút toán chênh lệch 63.200 đ | Bút toán ghi nhận hàng thiếu khi kiểm kê | 3.6.3.1 | 14,5 cm |
| KK-4 | `thu_kho` | Cùng màn hình, không có nút *Apply* | Thủ kho chỉ ghi được số đếm, không áp chênh lệch | 3.6.3.2 | 14,5 cm |
| KK-5 | `quan_ly_kho` | Sau *Apply*, lô còn 718 | Tồn kho sau khi quản lý kho duyệt chênh lệch | 3.6.3.1 | 14,5 cm |

### Hóa đơn, thu tiền (3.7.3)

| Mã | Tài khoản | Màn hình, dữ liệu | Caption | Dùng ở mục | Chèn rộng |
| --- | --- | --- | --- | --- | --- |
| TT-1 | `ke_toan` | `INV/2026/00005`, 10 gói | Hóa đơn tính theo số lượng khách thực nhận | 3.7.3.1 | 14,5 cm |
| TT-2 | `ke_toan` | Hộp thoại *Pay*, sổ *Cash* | Ghi nhận tiền mặt khách trả | 3.7.3.1 | 14,5 cm |
| TT-3 | `ke_toan` | `INV/2026/00003`, thẻ *Journal Items* | Bút toán doanh thu, thuế và giá vốn | 3.7.3.1 | 14,5 cm |
| TT-4 | `ke_toan` | Hóa đơn, lọc *Overdue* | Danh sách hóa đơn quá hạn | 3.7.3.2 | 14,5 cm |
| TT-5 | `ke_toan` | *Aged Partner Balance* | Báo cáo tuổi nợ khách hàng | 3.7.3.2, 4.6 | 14,5 cm |
| TT-6 | `ke_toan` | `INV/2026/00003` sau khi thu | Hóa đơn đã thu đủ tiền | 3.7.3.1 | 14,5 cm |

### Chương 4

| Mã | Tài khoản | Màn hình, dữ liệu | Caption | Dùng ở mục | Chèn rộng |
| --- | --- | --- | --- | --- | --- |
| TK-1 | `admin` | *Apps*, tìm "Phan Lam" | Các module nhóm tự phát triển | 4.4 | 14,5 cm |
| TK-2 | (không đăng nhập) | GitHub Actions, lần chạy CI của PR | Kiểm tra tự động khi đưa code lên GitHub | 4.1 | 14,5 cm |
| TK-3 | Khách sạn Ngọc Hân | Portal, trang chọn hàng | Khách chọn hàng trên portal | 4.4 | 14,5 cm |
| TK-4 | Khách sạn Ngọc Hân | Portal, trang công nợ | Khách xem công nợ và hóa đơn | 4.4 | 14,5 cm |
| TK-5 | `quan_ly_kho` | *Moves History* của lô vừa nhận | Truy xuất đường đi của một lô | 4.5, 4.6 | 14,5 cm |
| TK-6 | `quan_ly_kho` | *Valuation* | Báo cáo giá trị tồn kho | 4.6 | 14,5 cm |
| TK-7 | `ql_ban_hang` | *Sales Analysis* theo nhóm hàng | Doanh số đặt hàng theo nhóm hàng | 4.6 | 14,5 cm |
| TK-8 | Khách sạn Ngọc Hân | Portal, giỏ hàng | Khách kiểm tra giỏ và gửi đơn | 4.4 | 14,5 cm |
| TK-9 | Khách sạn Ngọc Hân | Portal, đơn vừa gửi | Đơn trên portal ở trạng thái chờ duyệt | 4.4 | 14,5 cm |
| TK-10 | Khách sạn Ngọc Hân | Portal, đơn sau khi được xác nhận | Khách theo dõi trạng thái đơn hàng | 4.4 | 14,5 cm |

### Ảnh phải chụp tay

| Ảnh | Vì sao | Dùng ở mục |
| --- | --- | --- |
| Tay cầm iPhone quét nhãn dán trên ô kệ hoặc thùng hàng | Cần thiết bị thật. Cũng là lần thử camera thật của bản `/scan` mới | 2.3.2, 3.4.3.1 |
| Nhãn mã vạch đã in (ô kệ, thùng) | Cần in ra giấy | 2.3.2 |
| Ảnh kho thật của công ty, nếu được phép | Nhóm phải tự chụp và xin phép | 1.5 |
