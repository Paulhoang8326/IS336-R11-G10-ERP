# Kịch bản demo và danh sách ảnh

## 1. Chuẩn bị

Dùng cho: 4.5.

- **Không demo trên `pl_moc`.** Nhân bản sang database khác, vì kịch bản tạo đơn, phiếu và bút toán thật.
- Đặt mật khẩu trên bản nhân bản. Không đưa mật khẩu vào ảnh hay báo cáo.
- `pl_moc` chưa được nâng cấp. Sau khi nhân bản phải nâng cấp bản đó theo nhánh `fix/warehouse-flow`:
  1. Cập nhật `pl_credit_hold`, `pl_delivery_route`, `pl_scan_mobile`; cài `auditlog`, `account_financial_report`, `auth_password_policy`.
  2. Chạy `setup_security.py`, `setup_roles.py`, rồi `seed_import.py` (để có ngày cảnh báo cận date).
- Mỗi vai trò dùng đúng tài khoản của mình, không dùng `admin`.
- Kho dùng `may_quet_kho`, mở `http://localhost:8069/scan`. Không có camera thì bấm *Gõ mã*.
- Số chứng từ và % hạn dùng dưới đây đúng khi chạy trên bản nhân bản mới của `pl_moc`, ngày 25/12/2026, giao 26/12/2026. Chạy ngày khác thì % hạn dùng, ngày và có thể cả lô được giữ sẽ đổi.

Cách nhanh hơn: `scripts/make_demo_db.py` dựng sẵn `pl_demo` từ `pl_moc` với 80 đơn trong ngày, đủ tài khoản, hạn dùng tính theo ngày chạy. Kịch bản 13 bước và lời thuyết minh: [demo_script.md](../demo_script.md). `scripts/check_demo.py` chạy tự động cả 13 bước, PASS ngày 25/12/2026. Kịch bản dưới đây gọn hơn, theo một mã hàng, hợp để viết Bảng 4.1.

## Kịch bản đầu – cuối

Dùng cho: Bảng 4.1.

Một mã nước mắm đi trọn vòng: bán cho hai nhóm khách, tồn xuống dưới mức tối thiểu, mua bù, nhận hàng, giao, thu tiền, kiểm kê, truy xuất lô. Thêm một đơn gạo vượt hạn mức công nợ.

**Đã chạy trọn ngày 25/12/2026** theo luồng mới, trên bản khôi phục của `pl_moc` đã nâng cấp, qua XML-RPC và API `/scan`, đúng tài khoản từng vai trò. Cột kết quả là số thật của lần chạy. Riêng bước 7, 10, 11 đã bấm thử thêm trên trình duyệt với phiếu khác.

Dữ liệu vào:

| | Giá trị |
| --- | --- |
| Nước mắm | `NCC01-0054`, mã vạch `2990000000545`, ô `A-03-2`, Min 450, Max 1.080, tồn 450 |
| Gạo ST25 | `NCC01-0154`, mã vạch `2990000001542`, ô `A-10-3` |
| Khách | `KH0007` Tạp hóa Dượng Hai (30%); `KH0070` Khách sạn Đại Lợi (60%); `KH0016` Siêu thị mini Hoàng Long (50%, hạn mức 52.000.000 đ) |

| # | Ai | Thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| 1 | `nv_kinh_doanh` | Tạo báo giá cho `KH0007`, 24 chai nước mắm, giao ngày mai. *Confirm* | `S00084` 920.160 đ, *Sales Order*. Phiếu xuất giữ lô `L250925` (còn 36,5%) |
| 2 | `nv_kinh_doanh` | Tạo đơn y hệt cho `KH0070`. *Confirm* | `S00085`. Bỏ qua hai lô cũ, giữ lô `L260910` (còn 85,1%) |
| 3 | `nv_kinh_doanh` | Tạo đơn 470 bao gạo cho `KH0016`. *Confirm* | `S00086` 54.653.292 đ bị giữ: vượt hạn mức 2.653.292 đ. Chưa có phiếu xuất |
| 4 | `ql_ban_hang` | Mở `S00086`, *Approve Credit* | *Sales Order*, phiếu xuất *Ready* |
| 5 | `nv_mua_hang` | *Replenishment*, tìm nước mắm, *Order*. Mở RFQ, *Confirm Order* | Tồn dự báo 402, gợi ý 678. `P00001` 23.138.784 đ, *To Approve* |
| 6 | `giam_doc` | *Requests for Quotation*, lọc *To Approve*, *Approve Order* | *Purchase Order*, có phiếu `PL/IN/00001` |
| 7 | `may_quet_kho` | *Nhận hàng*. Quét sản phẩm trước để thấy báo lỗi, rồi quét `A-03-2`, sản phẩm, gõ lô `L261215`. Thử HSD 15/01/2028, rồi sửa thành 04/12/2028, số lượng 678 | Báo "Mã không đúng bước đang quét". HSD đầu bị cảnh báo: còn 54%, dưới mức 70%. HSD sau thì phiếu hoàn tất, lô lưu đúng 04/12/2028. Nợ 1560 / Có 1510: 21.424.800 đ |
| 8 | `ke_toan` | Trên `P00001`: *Create Bill*, ngày hóa đơn, *Confirm* | `BILL/2026/12/0001` 23.138.784 đ, đến hạn 24/01/2027 |
| 9 | `dieu_phoi` | *Delivery Plans*, *New*, ngày mai, *Compute Routes*, *Confirm* | `DP/2026/0001`: xe `XE03`, 3 điểm, 2.378,8 kg (95,2%), 11,4 km, `BATCH/00001` |
| 10 | `may_quet_kho` | *Soạn hàng xuất*, soạn cả 3 phiếu. Ở phiếu của khách sạn quét thử lô `L251214` | Báo *Sai lô*, nhắc quét lại số lô. Đủ hàng thì phiếu "đã soạn, chờ giao". **Tồn vẫn 1.128**, phiếu vẫn *Ready*, vẫn trong `BATCH/00001` |
| 11 | `dieu_phoi` | Xe về: khách sạn chỉ nhận 18. Sửa *Quantity* 24 thành 18, *Validate*, *No Backorder*. *Validate* hai phiếu kia | Ba phiếu *Done*, không có phiếu bổ sung. **Tồn còn 1.086** (trừ 24 và 18). Đơn `S00085` đã giao 18 |
| 12 | `ke_toan` | *Create Invoice* cho 3 đơn, *Confirm*. Hóa đơn của tạp hóa: *Pay*, sổ *Cash* | `INV/2026/00001` 920.160 đ *Paid*; `INV/2026/00002` 690.120 đ, tính theo 18 chai; `INV/2026/00003` 54.653.292 đ |
| 13 | `nv_kinh_doanh` | Tạo đơn mới cho `KH0016`, 6 chai nước mắm. *Confirm* | `S00087` 223.139 đ, vẫn bị giữ, vì công nợ 54.653.292 đ đã vượt hạn mức |
| 14 | `may_quet_kho`, `thu_kho`, `quan_ly_kho` | *Kiểm kê* trên `/scan`: đếm lô `L261215` được 676. Thủ kho thử Apply. Quản lý kho mở *Physical Inventory*, *Apply* | Đếm xong tồn vẫn 678. Thủ kho không có nút Apply, gọi API bị từ chối. Quản lý kho Apply: còn 676, Nợ 13811 / Có 1560: 63.200 đ |
| 15 | `quan_ly_kho` | *Moves History*, tìm lô `L261215`, rồi `L260910` | Lô `L261215`: nhận từ NCC, kiểm kê. Lô `L260910`: giao cho khách sạn 18 |

Lưu ý khi demo:

- Bước 9 và 10 đổi thứ tự được: phiếu đã soạn vẫn vào kế hoạch giao.
- Thủ kho hoặc máy quét thử *Validate* phiếu giao khách sẽ bị từ chối. Nên demo để cho thấy phân quyền.

**Phần portal** làm riêng: khách đặt đơn trên `http://localhost:3000`, NVKD xác nhận trên Odoo. Portal phải trỏ vào bản nhân bản, và khách phải có *Salesperson* là `nv_kinh_doanh`. API portal đã kiểm bằng `scripts/check_portal.py` và bước 5 của `check_demo.py`, chưa bấm trên giao diện.

## 2. Danh sách ảnh cần chụp

Dùng cho: các mục Minh họa 3.2.3 đến 3.7.3, chương 4. Mã hình là mã tạm, khi chèn vào Word thì đánh số theo mục.

Quy ước chụp: giao diện tiếng Anh thống nhất, phóng to vừa đủ đọc, che địa chỉ máy và thông tin đăng nhập, chụp đúng thứ tự kịch bản.

### Bán hàng (3.2.3)

| Mã | Tài khoản | Màn hình | Dữ liệu | Caption |
| --- | --- | --- | --- | --- |
| BH-1 | `nv_kinh_doanh` | Form báo giá trước *Confirm* | `S00084` | Báo giá cho khách tạp hóa |
| BH-2 | `nv_kinh_doanh` | Đơn đã xác nhận, nút *Delivery* | `S00084` | Đơn bán đã xác nhận và phiếu xuất được tạo |
| BH-3 | `nv_kinh_doanh` | Báo giá bị giữ, có lý do | `S00086`, sau bước 3 | Đơn vượt hạn mức công nợ được giữ chờ duyệt |
| BH-4 | `ql_ban_hang` | Cùng đơn, nút *Approve Credit*, *Reject Credit* | `S00086` | Quản lý bán hàng duyệt đơn vượt hạn mức |
| BH-5 | `ql_ban_hang` | Lịch sử (chatter) sau khi duyệt | `S00086` | Hệ thống ghi người duyệt và lý do |

### Mua hàng (3.3.3)

| Mã | Tài khoản | Màn hình | Dữ liệu | Caption |
| --- | --- | --- | --- | --- |
| MH-1 | `nv_mua_hang` | *Replenishment* | Nước mắm, trước khi *Order* | Gợi ý đặt hàng theo mức tồn Min/Max |
| MH-2 | `nv_mua_hang` | RFQ sau *Confirm Order* | `P00001` | Đơn mua chờ Giám đốc duyệt |
| MH-3 | `giam_doc` | Danh sách lọc *To Approve*, hoặc form có *Approve Order* | `P00001` | Giám đốc duyệt đơn mua |
| MH-4 | `ke_toan` | Hóa đơn NCC | `BILL/2026/12/0001` | Hóa đơn nhà cung cấp lập theo số lượng thực nhận |
| MH-5 | `thu_kho` | Phiếu nhập và backorder | Nhận thiếu một đơn mua | Nhà cung cấp giao thiếu, hệ thống tạo phiếu bổ sung |

### Nhập kho (3.4.3)

| Mã | Tài khoản | Màn hình | Dữ liệu | Caption |
| --- | --- | --- | --- | --- |
| NK-1 | `may_quet_kho` | `/scan`, màn hình đầu | | Trang quét trên điện thoại |
| NK-2 | `may_quet_kho` | Báo lỗi khi quét sai thứ tự | `PL/IN/00001` | Hệ thống từ chối mã quét sai bước |
| NK-3 | `may_quet_kho` | Nhập HSD và số lượng | Lô `L261215`, 678 | Nhập hạn dùng in trên bao bì và số lượng nhận |
| NK-6 | `may_quet_kho` | Cảnh báo HSD thấp | HSD 15/01/2028 | Hệ thống cảnh báo lô còn dưới 70% hạn dùng |
| NK-4 | `thu_kho` | Phiếu nhập trên Odoo, cột ô đến | Trước khi nhận | Hệ thống gợi ý ô cất hàng theo quy tắc putaway |
| NK-5 | `thu_kho` | Form lô, thẻ *Dates* | `L261215` | Thông tin lô và hạn sử dụng |

### Xuất kho, giao hàng (3.5.3)

| Mã | Tài khoản | Màn hình | Dữ liệu | Caption |
| --- | --- | --- | --- | --- |
| XK-1 | `dieu_phoi` | Chi tiết phiếu xuất | `PL/OUT/00001`, lô `L250925` | Khách tạp hóa được giữ lô hết hạn sớm nhất |
| XK-2 | `dieu_phoi` | Chi tiết phiếu xuất | `PL/OUT/00002`, lô `L260910` | Khách sạn được giữ lô còn đủ 60% hạn dùng |
| XK-3 | `dieu_phoi` | Kế hoạch giao, thẻ *Trips* | Bộ 81 đơn, đủ 4 xe | Kết quả chia tuyến cho bốn xe |
| XK-4 | `dieu_phoi` | Google Maps của một chuyến | Như trên | Tuyến đường của một chuyến giao |
| XK-5 | `dieu_phoi` | Thẻ *Unassigned* | Đơn quá tải | Phiếu vượt tải trọng xe lớn nhất |
| XK-6 | `dieu_phoi` | PDF *Loading Sheet* | Một chuyến | Phiếu xếp hàng lên xe |
| XK-7 | `may_quet_kho` | `/scan` báo *Sai lô* | `PL/OUT/00002`, quét `L251214` | Hệ thống từ chối lô không đúng |
| XK-8 | `may_quet_kho` | `/scan`, danh sách có nhãn *Soạn thiếu* | Một phiếu kết thúc khi còn thiếu | Phiếu soạn thiếu được đánh dấu |
| XK-9 | `dieu_phoi` | Form phiếu xuất, *Picking Status* = *Picked*, trước Validate | `PL/OUT/00002` | Hàng đã soạn, chưa trừ tồn |
| XK-10 | `dieu_phoi` | *Quantity* sửa thành 18, hộp thoại backorder | `PL/OUT/00002` | Điều phối ghi số lượng khách thực nhận |
| XK-11 | `thu_kho` | Thông báo lỗi khi bấm Validate | Một phiếu giao khách | Thủ kho không được xác nhận giao hàng |

XK-3 đến XK-5 cần nhiều đơn: xác nhận 81 báo giá có sẵn trên một bản nhân bản khác, theo [delivery_route.md](../delivery_route.md#dùng-trên-giao-diện).

### Kiểm kê (3.6.3)

| Mã | Tài khoản | Màn hình | Dữ liệu | Caption |
| --- | --- | --- | --- | --- |
| KK-1 | `may_quet_kho` | `/scan` > *Kiểm kê* | Ô `A-03-2`, lô `L261215` | Nhập số đếm bằng điện thoại |
| KK-2 | `quan_ly_kho` | *Physical Inventory*, cột *Difference* | Lệch -2 | Chênh lệch giữa số đếm và số trên hệ thống |
| KK-3 | `ke_toan` | Bút toán chênh lệch | 63.200 đ | Bút toán ghi nhận hàng thiếu khi kiểm kê |
| KK-4 | `thu_kho` | *Physical Inventory* không có nút Apply | Cùng lô | Thủ kho chỉ ghi được số đếm |

### Hóa đơn, thu tiền (3.7.3)

| Mã | Tài khoản | Màn hình | Dữ liệu | Caption |
| --- | --- | --- | --- | --- |
| TT-1 | `ke_toan` | Hóa đơn bán | `INV/2026/00002`, 18 chai | Hóa đơn tính theo số lượng khách thực nhận |
| TT-2 | `ke_toan` | Hộp thoại *Pay* | `INV/2026/00001` | Ghi nhận tiền mặt khách trả |
| TT-3 | `ke_toan` | Thẻ *Journal Items* | `INV/2026/00001` | Bút toán doanh thu, thuế và giá vốn |
| TT-4 | `ke_toan` | Danh sách hóa đơn lọc *Overdue* | Cần một hóa đơn lùi ngày trên bản nhân bản | Danh sách hóa đơn quá hạn |
| TT-5 | `ke_toan` | *Aged Partner Balance* | `pl_demo` sau khi chạy `seed_history.py` | Báo cáo tuổi nợ khách hàng |

### Chương 4

| Mã | Tài khoản | Màn hình | Dữ liệu | Caption |
| --- | --- | --- | --- | --- |
| TK-1 | `admin` | *Apps*, lọc module `pl_` | | Các module nhóm tự phát triển |
| TK-2 | | GitHub Actions, một lần `CI` xanh | Nhánh `main` | Kiểm tra tự động khi đưa code lên |
| TK-3 | Khách demo | Portal, trang chọn hàng | | Khách đặt hàng trên portal |
| TK-4 | Khách demo | Portal, trang công nợ | Bản nhân bản có hóa đơn | Khách xem công nợ |
| TK-5 | `quan_ly_kho` | *Moves History* của một lô | `L260910` | Truy xuất đường đi của một lô |
| TK-6 | `quan_ly_kho` | *Inventory > Reporting > Valuation* | | Báo cáo giá trị tồn kho |
| TK-7 | `ql_ban_hang` | *Sales > Reporting > Sales* | Sau khi xác nhận 81 đơn | Phân tích bán hàng |

TODO: cần bổ sung - toàn bộ ảnh. Lần này chưa chụp ảnh nào.
