# Nghiệp vụ kho – vận

Mỗi phần gồm: khái niệm, vì sao nhà phân phối cần, nhóm làm thế nào, giới hạn. Khái niệm viết ở mức định nghĩa ngắn, **chưa có nguồn trích dẫn**. Nhóm phải tìm nguồn trước khi đưa vào chương 2.

## 1. Lô, hạn dùng và FEFO

Dùng cho: 2.3.1.

**Khái niệm.** Lô là nhóm hàng cùng mã, cùng đợt sản xuất, cùng hạn dùng. FEFO (First Expired, First Out) là lấy lô hết hạn sớm nhất trước. FIFO lấy lô nhập trước ra trước. Hai cách cho kết quả khác nhau khi hàng nhập sau lại có hạn ngắn hơn.

TODO: cần bổ sung - nguồn trích dẫn cho định nghĩa lô, FEFO, FIFO (giáo trình quản trị kho hoặc tài liệu Odoo).

**Vì sao cần.** Phần lớn hàng của công ty là thực phẩm, đồ uống. Lấy nhầm lô mới thì lô cũ nằm lại tới khi phải hủy. Khách lớn còn yêu cầu hàng giao phải còn một phần hạn dùng, nên chỉ FEFO thôi chưa đủ.

**Nhóm làm thế nào**

| Phần | Cách làm |
| --- | --- |
| Chuẩn Odoo | Bật *Lots & Serial Numbers*, *Expiration Dates*. 22 nhóm hàng để *Force Removal Strategy* là FEFO |
| `pl_fefo_pick` | Mỗi khách có *Min. Shelf Life at Delivery (%)*. Khi giữ hàng, chỉ xét lô còn đủ mức này vào ngày giao, trong đó vẫn lấy lô hết hạn sớm nhất |
| Mức theo nhóm khách | Tạp hóa, quán ăn 30%; minimart 50%; khách sạn, căn tin khu công nghiệp 60% |
| Chặn khi giao | *Validate* phiếu có lô không đủ hạn thì báo lỗi |
| Khi nhận hàng | `/scan` bắt nhập hạn in trên bao bì, cảnh báo lô dưới 70%, từ chối lô hết hạn |
| Cảnh báo cận date | Khi lô còn 40% hạn dùng, trước mức 30% của khách dễ nhất. Trên `pl_demo` tại ngày 26/12/2026: 41 trên 377 lô |

Ví dụ lần chạy 26/12/2026 trên `pl_demo`, bột nếp `NCC01-0064`, giao 28/12/2026, cùng ô `A-06-2`:

| Lô | Còn lúc giao | Tạp hóa (30%) | Khách sạn (60%) |
| --- | --- | --- | --- |
| `L260616` | 45,7% | Được giữ | Bỏ qua |
| `L260907` | 68,8% | Đạt, nhưng xếp sau | Được giữ |
| `L261208` | 94,4% | Đạt, nhưng xếp sau | Đạt, nhưng xếp sau |

Cách viết module và công thức: [fefo_pick.md](../fefo_pick.md).

**Giới hạn**

- Tổng hạn dùng lấy theo sản phẩm, vì lô chưa có ngày sản xuất.
- Hạn dùng do người nhận gõ. Gõ sai thì FEFO sai; trang chỉ bắt được ngày đã qua, dưới 70% hoặc dài hơn hạn dùng của sản phẩm.
- Cảnh báo lô dưới 70% hạn dùng chỉ có ở `/scan`. Nhận trên form của Odoo thì không có cảnh báo, người nhận phải tự kiểm.
- `pl_moc` chưa nâng cấp nên ngày cảnh báo cận date trên đó vẫn trùng ngày hết hạn.

## 2. Mã vạch trong vận hành kho

Dùng cho: 2.3.2.

**Khái niệm.** Mã vạch là chuỗi ký tự in thành hình để máy đọc thay cho gõ tay. EAN-13 là loại mã 13 chữ số thường gặp trên hàng tiêu dùng, chữ số cuối dùng để kiểm tra.

TODO: cần bổ sung - nguồn trích dẫn về EAN-13 (tài liệu GS1) và về lợi ích của quét mã vạch trong kho.

**Vì sao cần.** Kho có nhiều mã gần giống nhau, chỉ khác dung tích hoặc hương. Nhìn bằng mắt không phân biệt được lô. Quét mã giúp lấy đúng ô, đúng sản phẩm, đúng lô, và ghi nhận ngay thay vì chép giấy rồi nhập lại.

**Nhóm làm thế nào**

- App *Barcode* của Odoo chỉ có ở bản Enterprise. Nhóm dùng module OCA `stock_barcodes`.
- Thứ tự quét bắt buộc khi nhập, xuất, kiểm kê: ô kệ → sản phẩm → lô. Quét sai bước hoặc sai lô thì không ghi gì.
- `pl_scan_mobile`: trang `/scan` cho điện thoại, có nhận hàng, soạn hàng xuất, kiểm kê. Soạn hàng không trừ tồn.
- `pl_barcode_camera`: quét bằng camera trong app *Barcodes*. `pl_product_barcode`: sinh mã EAN-13 nội bộ.
- Trên `pl_moc`: 150 sản phẩm, 146 quy cách thùng và các ô kệ đều có mã.

Cấu hình, cách dùng trên iPhone và kết quả thử: [barcode.md](../barcode.md), [barcode_check.md](../barcode_check.md).

**Giới hạn**

- Mã sản phẩm trong dữ liệu demo là mã nội bộ, không phải mã in trên bao bì thật.
- Camera cần HTTPS và cùng mạng Wi-Fi với máy chủ. Không quét được thì gõ mã.
- Bộ đọc mã có sẵn trong Odoo (ZXing 0.20) không đọc được Code 128 khi bên trái nhãn có vùng tối. Để nhãn trên nền sáng.
- `/scan` chưa hỗ trợ chuyển ô nội bộ.
- Chưa đo thời gian và tỷ lệ sai trước và sau khi quét. TODO: cần bổ sung - số liệu đo thực tế nếu muốn nêu lợi ích bằng con số.

## 3. Vị trí lưu trữ (bin) và quy tắc cất hàng (putaway)

Dùng cho: 2.3.3.

**Khái niệm.** Bin là ô kệ nhỏ nhất có mã riêng, nơi hàng thực sự nằm. Putaway là quy tắc chỉ ra hàng nhập về nên cất ở ô nào.

TODO: cần bổ sung - nguồn trích dẫn cho khái niệm bin, putaway.

**Vì sao cần.** Không có mã ô thì chỉ người cũ biết hàng để đâu. Có mã ô thì phiếu xuất chỉ thẳng tới ô, và kiểm kê được từng dãy.

**Nhóm làm thế nào**

- Một kho `PL`, 6 dãy A đến F theo nhà cung cấp, 240 ô. Mã ô dạng `A-03-2`: dãy, kệ, tầng.
- 172 quy tắc: 150 theo từng sản phẩm, xét trước; 22 theo nhóm hàng, dùng cho sản phẩm thêm sau.
- Phiếu nhập trên Odoo tự điền ô theo quy tắc. Lần chạy 26/12: nước mắm gợi ý ô `A-03-2`.
- `/scan` hiện đúng ô đó trước bước quét ô. Quét ô khác thì báo khác gợi ý, vẫn cho cất, vì ô gợi ý có thể đã đầy.

Sơ đồ ô và cách sinh: [seed_data.md](../seed_data.md#kho-và-xe).

**Giới hạn**

- Quy tắc trỏ tới dãy của nhà cung cấp, trong dãy thì gợi ý ô dùng gần nhất của sản phẩm (*Last Used*). Không xét ô còn chỗ hay không. Cất sang ô khác thì lần sau Odoo gợi ý theo ô mới.
- Thực tế công ty có 3 kho ở 2 địa điểm, đồ án gộp thành 1 kho.
- Ô gợi ý chỉ là gợi ý: hệ thống báo khi cất khác ô nhưng không chặn.

## 4. Tối ưu tuyến giao hàng

Dùng cho: 2.3.4.

**Khái niệm.** Bài toán: có một kho, nhiều xe có tải trọng giới hạn, nhiều điểm giao. Chia điểm cho xe và sắp thứ tự sao cho tổng quãng đường ngắn mà không xe nào quá tải. Tên gọi: định tuyến xe có ràng buộc tải trọng (CVRP). Số cách xếp tăng rất nhanh theo số điểm, nên thực tế thường dùng thuật toán gần đúng.

- Clarke-Wright: lúc đầu mỗi điểm một chuyến riêng, sau đó gộp dần các chuyến theo số km tiết kiệm được.
- 2-opt: đảo một đoạn của tuyến nếu làm tuyến ngắn hơn, lặp tới khi không cải thiện được nữa.

TODO: cần bổ sung - nguồn trích dẫn cho CVRP, thuật toán Clarke-Wright và 2-opt.

**Vì sao cần.** Công ty có 400 đến 500 đơn mỗi ngày và 10 xe. Chia tuyến theo kinh nghiệm phụ thuộc vào một người và khó tránh quá tải.

**Nhóm làm thế nào**

- Module `pl_delivery_route`, thuật toán viết bằng Python thuần, có unit test.
- Đầu vào: phiếu xuất *Ready*, tọa độ khách, tải trọng xe. Khoảng cách là đường chim bay nhân 1,3.
- Mỗi chuyến tối đa 25 điểm (sửa được).
- Đầu ra: chuyến của từng xe, thứ tự điểm, km, link Google Maps, Batch Transfer, phiếu xếp hàng.

Lần chạy 26/12/2026 trên `pl_demo`, 85 phiếu giao ngày 28/12: 4 xe, 84 điểm, 6.869,8 kg, 61,0 km. Thêm một phiếu 3.019,8 kg thì phiếu đó không xếp được vì nặng hơn xe lớn nhất. Bảng đầy đủ: [delivery_route.md](../delivery_route.md#đã-kiểm-tra).

**Giới hạn**

- Quãng đường là ước lượng, không phải đường thật. Tọa độ khách trong bộ demo sinh ngẫu nhiên quanh Cần Thơ.
- Mỗi xe một chuyến mỗi ngày. Chưa xét giờ nhận hàng của khách, thời gian dỡ hàng, thể tích.
- Kết quả tốt nhưng không bảo đảm ngắn nhất.
- Chưa so sánh với cách chia tuyến thực tế của công ty. TODO: cần bổ sung - tuyến và số km thật một ngày của công ty nếu muốn nêu mức tiết kiệm.
