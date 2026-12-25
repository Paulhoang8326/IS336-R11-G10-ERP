# Kịch bản demo và danh sách ảnh

## 1. Chuẩn bị

Dùng cho: 4.5.

- **Không demo trên `pl_moc`.** Nhân bản sang database khác, vì kịch bản tạo đơn, phiếu và bút toán thật.
- Đặt mật khẩu trên bản nhân bản. Không đưa mật khẩu vào ảnh hay báo cáo.
- `pl_moc` không có tài khoản kế toán, điều phối, quản lý kho. Các bước này dùng `admin`, và ghi rõ trong báo cáo.
- Kho dùng `may_quet_kho`, mở `http://localhost:8069/scan`. Không có camera thì bấm *Gõ mã*.
- Số chứng từ và % hạn dùng dưới đây đúng khi chạy trên bản nhân bản mới của `pl_moc`, ngày 25/12/2026, giao 26/12/2026. Chạy ngày khác thì % hạn dùng, ngày và có thể cả lô được giữ sẽ đổi.

Nhánh `feature/demo-flow` có kịch bản 13 bước trên database `pl_demo` và script dựng, kiểm tra tự động. Nhánh này chưa vào `main` và chưa rà lại trong lần này. Nên dùng khi đã gộp ([quyết định 6](00_doi_chieu.md#6-dữ-liệu-để-demo-và-chụp-ảnh)).

## Kịch bản đầu – cuối

Dùng cho: Bảng 4.1.

Một mã nước mắm đi trọn vòng: bán cho hai nhóm khách, tồn xuống dưới mức tối thiểu, mua bù, nhận hàng, giao, thu tiền, kiểm kê, truy xuất lô. Thêm một đơn gạo vượt hạn mức công nợ.

**Đã chạy trọn ngày 25/12/2026** trên bản nhân bản qua XML-RPC và API `/scan`. Cột kết quả là số thật của lần chạy; riêng bước 13 chạy sau bước 15. **Chưa bấm tay trên giao diện.**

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
| 7 | `may_quet_kho` | *Nhận hàng*. Quét sản phẩm trước để thấy báo lỗi, rồi quét `A-03-2`, sản phẩm, gõ lô `L261220`, nhập 678 | Báo "Mã không đúng bước đang quét", sau đó phiếu tự hoàn tất. Lô có hạn 17/12/2028. Nợ 1560 / Có 1510: 21.424.800 đ |
| 8 | `admin` (kế toán) | Trên `P00001`: *Create Bill*, ngày hóa đơn, *Confirm* | `BILL/2026/12/0001` 23.138.784 đ, đến hạn 24/01/2027 |
| 9 | `admin` (điều phối) | *Delivery Plans*, *New*, ngày mai, *Compute Routes*, *Confirm* | `DP/2026/0001`: xe `XE03`, 3 điểm, 2.378,8 kg (95,2%), 11,4 km, `BATCH/00001` |
| 10 | `may_quet_kho` | *Soạn hàng xuất*, soạn cả 3 phiếu. Ở phiếu của khách sạn quét thử một lô khác | Lô khác bị từ chối. Đủ hàng thì phiếu sang *Done* |
| 11 | `admin` (kho) | Khách sạn nhận thiếu 6 chai: *Return* trên phiếu xuất, 6 chai, *Validate* | Hàng về đúng lô `L260910`. Đơn `S00085` còn đã giao 18 |
| 12 | `admin` (kế toán) | *Create Invoice* cho 3 đơn, *Confirm*. Hóa đơn của tạp hóa: *Pay*, sổ *Cash* | `INV/2026/00001` 920.160 đ *Paid*; `INV/2026/00002` 690.120 đ, tính theo 18 chai; `INV/2026/00003` 54.653.292 đ |
| 13 | `nv_kinh_doanh` | Tạo đơn mới cho `KH0016`, 6 chai nước mắm. *Confirm* | 223.139 đ, vẫn bị giữ, vì công nợ 54.653.292 đ đã vượt hạn mức |
| 14 | `may_quet_kho`, rồi `admin` (quản lý kho) | *Kiểm kê*: đếm lô `L261220` được 676. Trên Odoo: *Physical Inventory*, *Apply* | Tồn 678 còn 676. Nợ 13811 / Có 1560: 63.200 đ. Lần chạy 25/12 ghi số đếm trực tiếp trên Odoo bằng `admin` |
| 15 | `admin` | *Moves History*, tìm lô `L261220`, rồi `L260910` | Lô `L261220`: nhận từ NCC, kiểm kê. Lô `L260910`: giao cho khách sạn 24, trả về 6 |

Lưu ý khi demo:

- Bước 9 phải trước bước 10. Soạn trước thì phiếu không còn vào kế hoạch giao.
- Bước 10 trừ tồn ngay, trước khi xe đi. Nếu nhóm đổi `/scan` ([quyết định 1](00_doi_chieu.md#1-thời-điểm-validate-phiếu-xuất)) thì bước 10, 11 phải viết lại.
- Ở bước 10 muốn thấy thông báo *Sai lô* thì quét `L251214`, lô còn tồn trong cùng ô. Sau lỗi này phải quét lại từ ô kệ. Lô đã hết tồn sẽ ra thông báo tiếng Anh "No stock available".

**Phần portal** làm riêng: khách đặt đơn trên `http://localhost:3000`, NVKD xác nhận trên Odoo. Portal phải trỏ vào bản nhân bản, và khách phải có *Salesperson* là `nv_kinh_doanh`. Phần này chưa chạy lại trong lần này.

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
| MH-4 | `admin` | Hóa đơn NCC | `BILL/2026/12/0001` | Hóa đơn nhà cung cấp lập theo số lượng thực nhận |
| MH-5 | `admin` | Phiếu nhập và backorder | Nhận thiếu một đơn mua | Nhà cung cấp giao thiếu, hệ thống tạo phiếu bổ sung |

### Nhập kho (3.4.3)

| Mã | Tài khoản | Màn hình | Dữ liệu | Caption |
| --- | --- | --- | --- | --- |
| NK-1 | `may_quet_kho` | `/scan`, màn hình đầu | | Trang quét trên điện thoại |
| NK-2 | `may_quet_kho` | Báo lỗi khi quét sai thứ tự | `PL/IN/00001` | Hệ thống từ chối mã quét sai bước |
| NK-3 | `may_quet_kho` | Nhập số lượng | Lô `L261220`, 678 | Nhập số lượng nhận sau khi quét ô, sản phẩm, lô |
| NK-4 | `admin` | Phiếu nhập trên Odoo, cột ô đến | Trước khi nhận | Hệ thống gợi ý ô cất hàng theo quy tắc putaway |
| NK-5 | `admin` | Form lô, thẻ *Dates* | `L261220` | Thông tin lô và hạn sử dụng |

### Xuất kho, giao hàng (3.5.3)

| Mã | Tài khoản | Màn hình | Dữ liệu | Caption |
| --- | --- | --- | --- | --- |
| XK-1 | `admin` | Chi tiết phiếu xuất | `PL/OUT/00001`, lô `L250925` | Khách tạp hóa được giữ lô hết hạn sớm nhất |
| XK-2 | `admin` | Chi tiết phiếu xuất | `PL/OUT/00002`, lô `L260910` | Khách sạn được giữ lô còn đủ 60% hạn dùng |
| XK-3 | `admin` | Kế hoạch giao, thẻ *Trips* | Bộ 81 đơn, đủ 4 xe | Kết quả chia tuyến cho bốn xe |
| XK-4 | `admin` | Google Maps của một chuyến | Như trên | Tuyến đường của một chuyến giao |
| XK-5 | `admin` | Thẻ *Unassigned* | Đơn quá tải | Phiếu vượt tải trọng xe lớn nhất |
| XK-6 | `admin` | PDF *Loading Sheet* | Một chuyến | Phiếu xếp hàng lên xe |
| XK-7 | `may_quet_kho` | `/scan` báo *Sai lô* | `PL/OUT/00002`, quét `L251214` | Hệ thống từ chối lô không đúng |

XK-3 đến XK-5 cần nhiều đơn: xác nhận 81 báo giá có sẵn trên một bản nhân bản khác, theo [delivery_route.md](../delivery_route.md#dùng-trên-giao-diện).

### Kiểm kê (3.6.3)

| Mã | Tài khoản | Màn hình | Dữ liệu | Caption |
| --- | --- | --- | --- | --- |
| KK-1 | `may_quet_kho` | `/scan` > *Kiểm kê* | Ô `A-03-2`, lô `L261220` | Nhập số đếm bằng điện thoại |
| KK-2 | `admin` | *Physical Inventory*, cột *Difference* | Lệch -2 | Chênh lệch giữa số đếm và số trên hệ thống |
| KK-3 | `admin` | Bút toán chênh lệch | 63.200 đ | Bút toán ghi nhận hàng thiếu khi kiểm kê |

### Hóa đơn, thu tiền (3.7.3)

| Mã | Tài khoản | Màn hình | Dữ liệu | Caption |
| --- | --- | --- | --- | --- |
| TT-1 | `admin` | Hóa đơn bán | `INV/2026/00002`, 18 chai | Hóa đơn tính theo số lượng khách thực nhận |
| TT-2 | `admin` | Hộp thoại *Pay* | `INV/2026/00001` | Ghi nhận tiền mặt khách trả |
| TT-3 | `admin` | Thẻ *Journal Items* | `INV/2026/00001` | Bút toán doanh thu, thuế và giá vốn |
| TT-4 | `admin` | Danh sách hóa đơn lọc *Overdue* | Cần một hóa đơn lùi ngày trên bản nhân bản | Danh sách hóa đơn quá hạn |

### Chương 4

| Mã | Tài khoản | Màn hình | Dữ liệu | Caption |
| --- | --- | --- | --- | --- |
| TK-1 | `admin` | *Apps*, lọc module `pl_` | | Các module nhóm tự phát triển |
| TK-2 | | GitHub Actions, một lần `CI` xanh | Nhánh `main` | Kiểm tra tự động khi đưa code lên |
| TK-3 | Khách demo | Portal, trang chọn hàng | | Khách đặt hàng trên portal |
| TK-4 | Khách demo | Portal, trang công nợ | Bản nhân bản có hóa đơn | Khách xem công nợ |
| TK-5 | `admin` | *Moves History* của một lô | `L260910` | Truy xuất đường đi của một lô |
| TK-6 | `admin` | *Inventory > Reporting > Valuation* | | Báo cáo giá trị tồn kho |
| TK-7 | `admin` | *Sales > Reporting > Sales* | Sau khi xác nhận 81 đơn | Phân tích bán hàng |

TODO: cần bổ sung - toàn bộ ảnh. Lần này chưa chụp ảnh nào.
