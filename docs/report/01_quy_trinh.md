# Các quy trình nghiệp vụ trên hệ thống

Mô tả hệ thống trên `main` từ ngày 26/12/2026. Chỗ khác với báo cáo và BPMN xem [00_doi_chieu.md](00_doi_chieu.md).

**Cách đọc**

- "Đã chạy 25/12": chạy trên bản nhân bản của `pl_moc`, gọi đúng hàm của nút qua XML-RPC hoặc API `/scan`, bằng tài khoản của từng vai trò. Riêng nhận hàng, soạn hàng và Validate phiếu giao đã bấm thử trên trình duyệt.
- "Lần chạy 26/12": bấm trọn kịch bản trên trình duyệt, với bản sao của `pl_demo` (ngày mốc 28/12/2026). **Số liệu đưa vào báo cáo lấy từ lần này**, khớp với ảnh.
- Mỗi vai trò có tài khoản riêng: [phan_quyen.md](../phan_quyen.md#vai-trò).
- Giao diện Odoo để tiếng Anh, nên tên menu và nút ghi bằng tiếng Anh.
- Trang `/scan` là trang quét trên điện thoại do nhóm viết (`pl_scan_mobile`), giao diện tiếng Việt.

## 1. Tổng quan tích hợp

Dùng cho: 3.1.1, 3.1.2.

Mọi phân hệ dùng chung một database. Chứng từ của bước trước sinh ra chứng từ của bước sau, không nhập lại:

~~~text
Quy tắc Min/Max → RFQ → Purchase Order → Phiếu nhập PL/IN → Tồn theo ô, lô → Vendor Bill → Payment
                                                                  │
Báo giá (NVKD hoặc portal) → Sales Order → Phiếu xuất PL/OUT ─────┘ → Kế hoạch giao → Invoice → Payment
~~~

Điểm nối giữa kho, mua, bán và kế toán, số liệu của lần chạy 26/12 ([kịch bản](06_demo_va_anh.md#kịch-bản-đầu--cuối)):

| Sự kiện | Kho | Mua / Bán | Bút toán | Sổ |
| --- | --- | --- | --- | --- |
| Xác nhận đơn bán | Giữ lô theo FEFO, chưa trừ tồn | Đơn sang *Sales Order* | Không có | |
| Validate phiếu nhập | Cộng tồn theo ô, lô | *Received* trên PO tăng | Nợ 1560 / Có 1510: 22.752.000 | STJ |
| Confirm hóa đơn NCC | | *Billed* tăng | Nợ 1510: 22.752.000; Nợ 1331: 1.820.160 / Có 3311: 24.572.160 | BILL |
| Validate phiếu xuất | Trừ tồn | *Delivered* trên đơn bán tăng | Nợ 1570 / Có 1560: 2.286.000 | STJ |
| Confirm hóa đơn bán | | *Invoiced* tăng | Nợ 1311: 2.881.008 / Có 5110: 2.667.600, Có 33311: 213.408. Cùng lúc Nợ 6320 / Có 1570: 2.286.000 | INV |
| Khách trả tiền | | Hóa đơn *Paid* | Nợ 1131 / Có 1311 | CSH1 hoặc BNK1 |
| Kiểm kê thiếu | Trừ tồn | | Nợ 13811 / Có 1560: 63.200 | STJ |

Ghi chú kế toán:

- Tài khoản 1510 và 1570 là tài khoản trung gian giữa phiếu kho và hóa đơn. Giá vốn chỉ vào 6320 khi xuất hóa đơn, không phải khi xuất kho. Cách gán tài khoản: [scripts/seminar3/README.md](../../scripts/seminar3/README.md#tài-khoản-kế-toán-đã-dùng).
- Tiền thu vào tài khoản trung gian 1131 *Outstanding Receipts*, chưa vào thẳng tiền mặt hay tiền gửi. Muốn chuyển sang tài khoản tiền phải có bước đối chiếu sổ quỹ, đồ án chưa làm bước này.

Cấu hình chung: một công ty, tiền VND, một kho `PL`, nhập 1 bước, xuất 1 bước, 240 ô kệ chia 6 dãy theo nhà cung cấp, xuất theo FEFO, giá vốn FIFO, định giá tồn tự động.

## 2. Bán hàng

Dùng cho: 3.2.

| # | Ai | Màn hình, nút | Odoo xử lý | Chứng từ, trạng thái |
| --- | --- | --- | --- | --- |
| 1 | NV kinh doanh | *Sales > Orders > Quotations*, *New*. Chọn khách, sản phẩm, số lượng, *Delivery Date* | Lấy bảng giá, hạn thanh toán theo khách. Có cảnh báo khi nợ vượt hạn mức và khi đặt nhiều hơn hàng giao được | Báo giá `S...`, *Quotation* |
| 2 | NV kinh doanh | *Confirm*. Thiếu hàng thì hiện hộp hỏi lại, chọn *Confirm Anyway* hoặc *Back to Quotation* | `pl_credit_hold` xét hạn mức nợ và hóa đơn quá hạn | Không vi phạm: sang bước 4. Vi phạm: vẫn *Quotation*, *Pending Credit Approval*, Odoo giao việc To-Do cho quản lý |
| 3 | Quản lý bán hàng | *Approve Credit* hoặc *Reject Credit* trên đơn | Duyệt: tự xác nhận đơn. Từ chối: hủy đơn. Ghi người quyết định vào lịch sử của đơn | *Sales Order* hoặc *Cancelled* |
| 4 | Odoo | | Tạo phiếu xuất, giữ lô còn đủ hạn dùng theo nhóm khách, lô hết hạn sớm lấy trước | `PL/OUT/...`, *Ready* |
| 5 | Kho, điều phối, tài xế | Soạn và giao, xem [mục 5](#5-xuất-kho-và-giao-hàng) | Trừ tồn, ghi số đã giao | Phiếu xuất *Done* |
| 6 | Kế toán | *Create Invoice* trên đơn bán, *Confirm* | Hóa đơn theo số đã giao, không theo số đặt | `INV/...`, *Posted*. Tiếp [mục 7](#7-hóa-đơn-và-thu-tiền) |

Nhánh giữ đơn, lần chạy 26/12: đơn 11.628.360 đ của khách đang nợ 43.156.800 đ, hạn mức 49.000.000 đ, có một hóa đơn quá hạn, nên bị giữ. NV kinh doanh tự duyệt thì hệ thống từ chối. `ql_ban_hang` duyệt thì đơn được xác nhận và có phiếu xuất. Chi tiết quy tắc: [credit_hold.md](../credit_hold.md).

| Ngoại lệ | Xử lý trên hệ thống | Đã kiểm |
| --- | --- | --- |
| Vượt hạn mức hoặc có hóa đơn quá hạn | Bước 2, 3 | Đã chạy 25/12 |
| Quản lý tự bấm *Confirm* đơn vi phạm | Đơn qua thẳng, có ghi chú lý do | Đã chạy 25/12 |
| Đặt nhiều hơn hàng giao được | Báo giá nêu mặt hàng thiếu: đặt, giao được, thiếu. *Confirm* thì hỏi lại, không chặn. Lịch sử đơn ghi phần thiếu, phần đó chờ hàng về | [fefo_pick.md](../fefo_pick.md#cảnh-báo-khi-bán-nhiều-hơn-hàng-giao-được), 29/12/2026 |
| Không đủ lô còn đủ hạn dùng | Như trên, lô không đủ hạn không tính là giao được. Đơn vẫn xác nhận, chỉ giữ phần đạt. Phần thiếu giao sau hoặc bỏ | [fefo_pick.md](../fefo_pick.md#kiểm-tra), 17/11/2026 |
| Giao thiếu, hẹn giao bù | *Validate* phiếu với số thực giao, *Create Backorder* | [o2c_check.md](../o2c_check.md#kết-quả), 17/11/2026 |
| Giao thiếu, bỏ phần thiếu | *Validate*, *No Backorder* | Như trên |
| Khách nhận thiếu lúc giao | Điều phối sửa *Quantity* trước khi *Validate* | Lần chạy 26/12: đặt 12, nhận 10, hóa đơn 10 |
| Khách trả hàng sau khi phiếu đã *Done* | *Return* trên phiếu xuất. Số đã giao giảm, hóa đơn tính theo số còn lại | Đã chạy 25/12 trên bản cũ của luồng kho |

Công nợ dự kiến = hóa đơn chưa thu + đơn đã xác nhận chưa xuất hóa đơn + đơn đang xét, mỗi phần tính một lần. Với 81 đơn của ngày mốc, 5 đơn bị giữ.

## 3. Mua hàng

Dùng cho: 3.3.

| # | Ai | Màn hình, nút | Odoo xử lý | Chứng từ, trạng thái |
| --- | --- | --- | --- | --- |
| 1 | NV mua hàng | *Inventory > Operations > Procurement > Replenishment* | Liệt kê mã có tồn dự báo dưới Min, gợi ý số đặt lên tới Max, chẵn thùng | |
| 2 | NV mua hàng | *Order* trên dòng | Tạo RFQ cho nhà cung cấp của sản phẩm, gộp vào RFQ nháp đang có | `P...`, *RFQ* |
| 3 | NV mua hàng | *Purchase > Orders > Requests for Quotation*, sửa số lượng, giá, *Confirm Order* | Mọi đơn đều chờ duyệt, vì ngưỡng là 0 đ | *To Approve*, chưa có phiếu nhập |
| 4 | Giám đốc | Cùng menu, lọc *To Approve*, *Approve Order* hoặc *Cancel* | Duyệt thì tạo phiếu nhập | *Purchase Order*, `PL/IN/...` *Ready*; hoặc *Cancelled* |
| 5 | NV mua hàng | *Send PO by Email*, hoặc in PDF rồi gửi | Odoo không tự gửi. `pl_moc` chưa có mail server nên hiện phải in | |
| 6 | Kho | Nhận hàng, xem [mục 4](#4-nhập-kho) | | Phiếu nhập *Done* |
| 7 | Kế toán | *Create Bill* trên PO, nhập *Bill Date*, *Confirm* | Hóa đơn theo số thực nhận. Chưa nhận thì không lập được | `BILL/...`, *Posted* |
| 8 | Kế toán | *Pay* trên hóa đơn, sổ *Bank* hoặc *Cash* | Ghi thanh toán, trừ công nợ NCC | Hóa đơn *Paid* |

Lần chạy 26/12: tồn dự báo 360 dưới Min 450, Odoo gợi ý 720 chai, `P00001` trị giá 24.572.160 đ.

15 mã bán chạy có quy tắc Min/Max, đều đặt *Manual*. Odoo chỉ gợi ý, không tự tạo RFQ. Mã khác thì NV mua hàng tự lập RFQ. Công thức và số của từng mã: [p2p_check.md](../p2p_check.md#quy-tắc-tồn-minmax).

Ngoại lệ (giao thiếu, trả hàng lỗi, hóa đơn đến trước hàng, giao trễ, sai giá) đã có bảng xử lý và kết quả chạy ngày 24/11/2026 ở [p2p_check.md](../p2p_check.md#ngoại-lệ-quy-trình-mua-hàng).

## 4. Nhập kho

Dùng cho: 3.4.

| # | Ai | Màn hình, nút | Hệ thống xử lý | Chứng từ, trạng thái |
| --- | --- | --- | --- | --- |
| 1 | Kho | Kiểm hàng, hạn dùng trên bao bì. Quy định: nhận lô còn từ 70% hạn dùng | | |
| 2 | Kho | `/scan` > *Nhận hàng*, chọn phiếu hoặc quét mã phiếu | Hiện các dòng còn phải nhận | `PL/IN/...`, *Ready* |
| 3 | Kho | Xem *Ô gợi ý* rồi quét ô kệ | Hiện ô theo quy tắc putaway, trước khi quét. Quét ô khác thì báo "Ô ... khác ô gợi ý ..." nhưng vẫn cho làm tiếp. Quét mã không phải ô kệ thì từ chối | |
| 4 | Kho | Quét sản phẩm | Kiểm sản phẩm có trong phiếu | |
| 5 | Kho | Quét hoặc gõ số lô | Lô đã có thì hiện hạn đang lưu, không ghi đè. Lô mới thì đòi nhập hạn | |
| 6 | Kho | Nhập HSD in trên bao bì (lô mới) và số lượng | Dưới 70% thì cảnh báo, phải xác nhận mới ghi. Lô hết hạn thì từ chối. Nhận đủ thì phiếu tự hoàn tất: cộng tồn, cập nhật PO, ghi bút toán | *Done* |
| 7 | Kho | Nếu thiếu: *Hoàn tất phiếu*, chọn tạo phiếu bổ sung hoặc bỏ | Tạo backorder nếu chọn | Phiếu *Done* và backorder |

Lần chạy 26/12: lô `L261226`, HSD 15/11/2028, 720 chai vào ô `A-03-2`.

Có thể nhận ngay trên form phiếu của Odoo. Khi đó cũng thấy ô gợi ý, nhưng **không có cảnh báo 70% hạn dùng**: cảnh báo này chỉ có ở `/scan`.

| Ngoại lệ | Xử lý | Đã kiểm |
| --- | --- | --- |
| Quét sai thứ tự | Trang báo lỗi, không ghi gì | Đã chạy 25/12 |
| Lô đã có, bao bì ghi hạn khác | Trang không ghi đè. Quản lý kho kiểm và sửa *Expiration Date* ở *Inventory > Products > Lots / Serial Numbers* | Đã chạy 25/12: ghi đè bị từ chối |
| Lô dưới 70% hạn dùng | Trang cảnh báo. Người nhận từ chối, hoặc bấm *Vẫn nhận lô này* và phiếu ghi lại tên | Đã chạy 25/12 |
| Lô đã hết hạn | Trang không nhận | Đã chạy 25/12 |
| Quét ô khác ô gợi ý | Trang báo "Ô `A-01-2` khác ô gợi ý `A-01-1`" ở cả các bước sau. Vẫn nhận được, hàng nằm ở ô đã quét | `check_scan_mobile.py`, 25/12 |
| Giao thiếu, hàng lỗi | Backorder, *Return* | [p2p_check.md](../p2p_check.md#kết-quả) |

## 5. Xuất kho và giao hàng

Dùng cho: 3.5.

Soạn hàng và giao hàng là hai việc tách riêng. Soạn xong chỉ đánh dấu phiếu; tồn kho và số đã giao đổi khi điều phối *Validate*.

| # | Ai | Màn hình, nút | Hệ thống xử lý | Chứng từ, trạng thái |
| --- | --- | --- | --- | --- |
| 1 | Điều phối | *Inventory > Delivery Planning > Delivery Plans*, *New*. Chọn ngày giao, kho | | `DP/...`, *Draft* |
| 2 | Điều phối | *Compute Routes* | Lấy mọi phiếu xuất *Ready* tới ngày đó và mọi xe của kho. Chia phiếu cho xe theo tải trọng, số điểm; sắp thứ tự điểm | *Routed*. Phiếu không xếp được nằm ở thẻ *Unassigned* kèm lý do |
| 3 | Điều phối | Xem thẻ *Trips*, *Google Maps*. *Confirm* | Ghi chuyến, thứ tự điểm lên phiếu. Tạo một Batch Transfer cho mỗi chuyến | *Confirmed*, `BATCH/...` |
| 4 | Điều phối | *Print* trên chuyến | In *Loading Sheet*, điểm giao cuối xếp lên xe trước | PDF |
| 5 | Kho | `/scan` > *Soạn hàng xuất*. Quét ô, sản phẩm, lô theo lời nhắc | Sai lô thì từ chối. Lấy đủ thì ghi *Picked*; thiếu thì *Kết thúc soạn* để ghi *Picked Short*. Chưa trừ tồn | Phiếu vẫn *Ready*, vẫn trong chuyến và batch |
| 6 | Tài xế | Giao theo thứ tự điểm, thu tiền nếu khách trả ngay, báo số khách nhận | Ngoài hệ thống | Phiếu giao có ký nhận |
| 7 | Điều phối | Mở phiếu, sửa *Quantity* bằng số khách thực nhận, *Validate*. Còn thiếu thì chọn *Create Backorder* hoặc *No Backorder* | Trừ tồn theo lô, tăng số đã giao, ghi bút toán | *Done*, và backorder nếu chọn |

Lần chạy 26/12: 4 xe, 84 điểm giao, 6.869,8 kg, 61,0 km, tải từng xe 81% đến 96%. Khách sạn đặt 12 gói bột nếp: soạn xong tồn vẫn 60, Validate với số nhận 10 thì tồn còn 50.

Chỉ điều phối và quản lý kho *Validate* được phiếu giao khách. Thủ kho và máy quét bị từ chối, kể cả gọi qua API.

| Ngoại lệ | Xử lý | Đã kiểm |
| --- | --- | --- |
| Phiếu nặng hơn xe lớn nhất | Vào *Unassigned*. Tách phiếu hoặc thuê xe ngoài | [delivery_route.md](../delivery_route.md#đã-kiểm-tra), 17/11/2026 |
| Không đủ xe | Vào *Unassigned*, dời ngày hoặc tăng số điểm mỗi chuyến | Unit test của `pl_delivery_route` |
| Lô không đủ hạn dùng của khách | *Validate* bị chặn, báo lô và % còn lại | [fefo_pick.md](../fefo_pick.md#kiểm-tra), 17/11/2026 |
| Quét nhầm lô | Trang báo *Sai lô*, không ghi gì, nhắc quét lại số lô | Đã chạy 25/12 |
| Soạn thiếu | Phiếu hiện *Soạn thiếu* trên `/scan` và *Picked Short* trên Odoo. Lấy tiếp, hoặc giao phần đang có | Đã chạy 25/12 |
| Soạn thiếu vì không thấy hàng trên kệ | Ghi *Picked Short*, rồi **kiểm kê lại ô đó ngay**. Phần chưa lấy được nhả ra, đơn khác có thể giữ đúng số hàng không có thật. Quản lý kho *Apply* số đếm thì tồn mới đúng | Việc nhả hàng: đã chạy 25/12. Kiểm kê lại là quy định của kho, hệ thống không tự nhắc |
| Đơn tăng số lượng sau khi soạn | Phiếu chuyển lại thành *Picked Short* | Đã chạy 25/12 |
| Khách không nhận một mặt hàng | Sửa *Quantity* của dòng đó về 0 rồi *Validate* | Đã chạy 25/12 |

## 6. Kiểm kê

Dùng cho: 3.6.

| # | Ai | Màn hình, nút | Hệ thống xử lý | Kết quả |
| --- | --- | --- | --- | --- |
| 1 | Quản lý kho | *Inventory > Operations > Adjustments > Physical Inventory*, lọc theo dãy. Có thể dùng *Request a Count* để giao người và ngày đếm | Odoo 18 không có chứng từ "đợt kiểm kê" | Danh sách tồn theo ô, lô |
| 2 | Kho | `/scan` > *Kiểm kê*. Quét ô, sản phẩm, lô, nhập số đếm | Ghi *Counted Quantity*, chưa đổi tồn. Đếm lại thì số mới thay số cũ | *Difference* trên từng dòng |
| 3 | Quản lý kho | Xem *Difference*, cho đếm lại nếu cần, *Apply* | Sửa tồn, ghi bút toán chênh lệch | Dòng *Moves History* "Product Quantity Updated" |

Lần chạy 26/12: thiếu 2 chai, tồn 720 còn 718, Nợ 13811 / Có 1560 63.200 đ.

Bước 3 chỉ quản lý kho làm được. Người khác không thấy nút *Apply*, gọi qua API cũng bị từ chối; số đếm vẫn giữ.

Ngoại lệ: hàng hỏng hoặc hết hạn thì dùng *Scrap* (*Inventory > Operations > Adjustments > Scrap*). Lô thấy trên kệ mà không có trong hệ thống: tạo dòng đếm mới với lô đó. Hai cách này chỉ mô tả, chưa chạy thử.

## 7. Hóa đơn và thu tiền

Dùng cho: 3.7.

| # | Ai | Màn hình, nút | Odoo xử lý | Chứng từ, trạng thái |
| --- | --- | --- | --- | --- |
| 1 | Kế toán | *Sales > To Invoice > Orders to Invoice*, mở đơn, *Create Invoice* | Số lượng = đã giao - đã xuất hóa đơn | Hóa đơn *Draft* |
| 2 | Kế toán | *Confirm* | Ghi doanh thu, thuế, công nợ, giá vốn. Tính ngày đến hạn theo khách | `INV/...`, *Posted*, *Not Paid* |
| 3 | Kế toán | In PDF gửi khách. Khách có portal thì tự tải | Odoo không tự gửi | |
| 4 | Tài xế, khách | Nộp tiền mặt hoặc chuyển khoản | Ngoài hệ thống | |
| 5 | Kế toán | *Pay*, chọn sổ *Cash* hoặc *Bank*, *Create Payment* | Trừ công nợ. Trả một phần thì còn *Partially Paid* | Payment, hóa đơn *Paid* |
| 6 | Kế toán | *Invoicing > Customers > Invoices*, lọc *Overdue* | Liệt kê hóa đơn quá hạn | |

Lần chạy 26/12: bốn hóa đơn 2.881.008 đ (trả ngay, đã thu tiền mặt), 1.659.398 đ (15 ngày), 106.920 đ và 2.719.440 đ (30 ngày).

Ngoại lệ: khách nợ quá hạn thì đơn mới bị giữ ở [mục 2](#2-bán-hàng). Trả thiếu và ghi giảm bằng *Credit Note* là chức năng chuẩn của Odoo, chưa chạy thử trong đồ án. Báo cáo tuổi nợ: *Aged Partner Balance* ([bao_cao.md](../bao_cao.md#công-nợ-phải-thu)).

## 8. Đặt hàng qua portal

Dùng cho: 3.2 (kênh nhận đơn thứ ba), 4.4. Báo cáo hiện chưa có mục này.

| # | Ai | Màn hình | Hệ thống xử lý | Trạng thái khách thấy |
| --- | --- | --- | --- | --- |
| 1 | Khách | Đăng nhập portal bằng email được cấp | Backend xác thực với Odoo | |
| 2 | Khách | Chọn hàng, xem giá sỉ theo nhóm và tình trạng tồn | Đọc bảng giá, tồn từ Odoo | |
| 3 | Khách | Gửi đơn | Tạo báo giá nháp, *Source Document* là `Portal`. Đặt trước 17:00 giao hôm sau, từ 17:00 giao ngày kia. Giao việc "Duyệt đơn từ portal" cho NVKD | Chờ duyệt |
| 4 | Khách | Sửa hoặc hủy đơn | Chỉ được khi đơn còn là báo giá nháp | Chờ duyệt / hủy |
| 5 | NV kinh doanh | Mở báo giá trên Odoo, *Confirm* | Như bước 2 ở [mục 2](#2-bán-hàng), kể cả giữ công nợ | Đã xác nhận, Đang soạn hàng |
| 6 | Khách | Xem đơn, lô đã giao, hóa đơn, công nợ, tải PDF | Chỉ đọc dữ liệu của chính khách đó | Đang giao, Đã giao, Giao thiếu; "Đã giao, có trả hàng" khi khách trả lại |

Điều cần biết khi viết báo cáo:

- Portal chỉ tạo báo giá. Người xác nhận vẫn là NVKD trên Odoo.
- `nv_kinh_doanh` chỉ thấy đơn của mình. Khách chưa có *Salesperson* thì đơn portal gán cho `admin`. `scripts/setup_sales.py` gán `nv_kinh_doanh` cho các khách đó và chuyển đơn cũ của `admin` sang; chạy trước khi demo.
- Khách thấy "Đang giao" khi kế hoạch giao đã xác nhận và kho đã soạn xong phiếu trên `/scan`; mới lập tuyến mà chưa soạn thì vẫn là "Đang soạn hàng". "Đã giao" khi điều phối *Validate*. Phiếu không soạn qua `/scan` thì chuyển thẳng từ "Đang soạn hàng" sang "Đã giao". Giao không thành công thì điều phối bấm *Delivery Failed*, khách thấy "Chờ giao lại" và ngày mới.
- Giờ đặt trên portal là lúc khách gửi đơn, không đổi khi NVKD xác nhận (*Order Date* trên Odoo thì đổi thành giờ xác nhận).
- Giao đủ rồi khách trả hàng thì portal ghi "Đã giao, có trả hàng". Giao chưa đủ thì vẫn là "Giao thiếu", dù có trả thêm.
- `scripts/check_portal.py` chạy lại ngày 28/12/2026: pass cả 8 bước. API và màn hình: [portal/README.md](../../portal/README.md).
