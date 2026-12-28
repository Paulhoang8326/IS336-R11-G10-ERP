# Kiểm tra Procure-to-Pay

`scripts/check_p2p.py` chạy quy trình mua hàng, nhận hàng, hóa đơn nhà cung cấp (NCC), trả tiền và các ngoại lệ phía mua (giao thiếu, trả hàng, chưa nhận hàng) trên bản nhân bản của database chính, kiểm từng bước rồi xóa bản đó. Phía bán có [check_o2c.py](o2c_check.md).

Không ghi gì lên `pl_moc`: script chỉ đọc danh sách module của `pl_moc`, mọi thao tác khác làm trên `pl_p2p_check`.

## Chạy

~~~bash
python3 scripts/check_p2p.py                      # nhân bản pl_moc thành pl_p2p_check, xong thì xóa
python3 scripts/check_p2p.py --keep               # giữ pl_p2p_check để xem trên giao diện
python3 scripts/check_p2p.py --src pl_seed_fefo   # nhân bản database khác
python3 scripts/check_p2p.py --method-purchase    # thử âm: phải FAIL ở bước 2
~~~

~~~powershell
python scripts/check_p2p.py
python scripts/check_p2p.py --keep
~~~

Mật khẩu như `scripts/seminar3`: admin lấy từ `ODOO_PASSWORD` (không có thì hỏi), master từ `ODOO_MASTER_PASSWORD` hoặc `admin_passwd` trong `config/odoo.conf`. Chạy mất khoảng 5 giây. Sai điều nào thì in `FAIL: ...`, bảng tóm tắt và mã thoát khác 0; database check vẫn bị xóa, trừ khi có `--keep`.

## Các bước

Ngày mốc lấy từ `seed/demo/don_ban.csv` (bộ hiện tại: 29/10/2026), như `check_o2c.py`. Hạn dùng của mọi lô nhận = ngày mốc + *Expiration Time*. Mỗi đơn mua 10 thùng của cùng một mã: mã dầu ăn Wilmar (`NCC01`) đầu tiên trong `san_pham.csv` có quy cách thùng.

| Bước | Làm gì | Kiểm tra |
| --- | --- | --- |
| 0. Module, seed | In module nguồn đang thiếu trong số `purchase_stock`, `account`, `product_expiry`, `pl_fefo_pick` (`pl_fefo_pick` chỉ để `seed_import.py` ghi được hạn dùng tối thiểu của khách); cài phần thiếu trên bản nhân bản. Chạy lại `seed_import.py` lên bản nhân bản | `seed_import.py` không cảnh báo; Purchase Settings để *Bill Control* = `receive`; 150 sản phẩm seed có `purchase_method = receive` |
| 1. Ca chuẩn | Đơn A: nhận đủ 10 thùng, lô `LP2PA`, hạn dùng; *Create Bill*, ghi *Bill Date*, post; *Register Payment* toàn bộ từ sổ *Bank* | Lô vào một ô của `Dãy A - Wilmar` theo quy tắc cất hàng (các lần nhận sau cũng kiểm điều này); hóa đơn 10 thùng, tiền hàng = số lượng × giá nhập của seed, đến hạn = ngày hóa đơn + hạn thanh toán của NCC; hóa đơn *Paid*; công nợ phải trả NCC về 0 |
| 2. Giao thiếu, có backorder | Đơn B: nhận 6/10, *Create Backorder*, lập hóa đơn. Nhận nốt 4 từ backorder, lập hóa đơn lần 2 | Hóa đơn đầu 6 thùng, không phải 10; đúng một backorder còn 4 thùng; hóa đơn lần 2 là 4 thùng, tổng 10 |
| 3. Giao thiếu, không backorder | Đơn C: nhận 7/10, *No Backorder*, lập hóa đơn | Hóa đơn 7 thùng; đơn không còn move mở, *Billing Status* là *Fully Billed* |
| 4. Trả hàng lỗi | Sau bước 1: *Return* trên phiếu nhập của đơn A, 2 thùng, validate phiếu trả. *Create Bill* trên đơn A, post | Phiếu trả lấy đúng lô `LP2PA`, về *Vendors*; tồn lô giảm 2 thùng; Odoo lập vendor credit note 2 thùng, post được; công nợ ròng trên sổ = hóa đơn - credit note - đã trả |
| 5. Chưa nhận hàng | Đơn D: xác nhận, chưa nhận, *Create Bill* | Odoo từ chối (`UserError`), không có hóa đơn nào sinh ra |

Cuối cùng script in bảng tóm tắt từng bước PASS/FAIL kèm số đơn mua, phiếu nhập, phiếu trả, hóa đơn, payment, credit note. Chạy với `--keep` rồi tìm các số này trên giao diện để xem lại.

### Bill Control theo số lượng thực nhận

Nhóm lập hóa đơn NCC theo số lượng thực nhận. Khác với bên bán, đây đã là mặc định của Odoo 18, đọc trong source của image `odoo:18.0-20260926`:

- `addons/purchase/models/product.py`: `product.template.purchase_method`, nhãn *Control Policy*, lựa chọn `purchase` (*On ordered quantities*) và `receive` (*On received quantities*), là trường tính, lưu, sửa được (`compute='_compute_purchase_method'`, `precompute=True`, `store=True`, `readonly=False`). `_compute_purchase_method` đặt `purchase` cho sản phẩm `type == 'service'`; loại khác lấy giá trị mặc định của trường, không có thì `receive`.
- `addons/purchase/models/res_config_settings.py`: setting `default_purchase_method`, nhãn *Bill Control*, lựa chọn `purchase` (*Ordered quantities*) / `receive` (*Received quantities*), `default="receive"`, `default_model="product.template"`. Nằm ở Purchase > Configuration > Settings > Invoicing. Setting chỉ ghi `ir.default` cho sản phẩm tạo sau; sản phẩm đã có giữ nguyên.
- `addons/purchase/models/purchase_order_line.py`, `_compute_qty_invoiced`: `qty_to_invoice` = đã nhận - đã lập hóa đơn với `receive`, = đã đặt - đã lập hóa đơn với `purchase`.

`seed_import.py` vẫn đặt *Bill Control* = `receive` và ghi `purchase_method = receive` cho từng sản phẩm của seed ([seed_data.md](seed_data.md#dữ-liệu-vào-odoo-ở-đâu)), để kết quả không phụ thuộc mặc định của Odoo hay ai đó đã đổi tay. Database đang để mặc định thì script không đổi gì (`pl_moc`: 0 cài đặt, 0 sản phẩm phải sửa).

`--method-purchase` ghi `purchase_method = purchase` cho sản phẩm trên bản nhân bản sau khi chạy `seed_import.py`, để chắc bước 2 bắt được lỗi này.

### Vendor credit note khi trả hàng

Credit note được tạo từ đơn mua, bằng chính nút *Create Bill*. Các điểm đọc trong source:

1. *Return* trên phiếu nhập mở `stock.return.picking`, số lượng mặc định 0, người dùng điền số trả. `addons/stock_account/wizard/stock_picking_return.py` thêm `to_refund` (*Update quantities on SO/PO*), mặc định bật, chỉ hiện ở developer mode. Phiếu trả nối với move nhập gốc nên Odoo giữ đúng lô đã nhận, không chọn lô khác theo FEFO.
2. Validate phiếu trả thì `qty_received` giảm từ 10 còn 8 thùng (`addons/purchase_stock/models/purchase_order_line.py`, chỉ trừ khi `to_refund`). Đã lập hóa đơn 10 nên `qty_to_invoice` = -2, đơn về *Waiting Bills*.
3. *Create Bill* trên đơn lập chứng từ có tổng âm, `action_create_invoice` (`addons/purchase/models/purchase_order.py`) đổi nó thành credit note (`action_switch_move_type`): `move_type = in_refund`, số lượng dương 2 thùng.

Cách còn lại là nút *Credit Note* trên hóa đơn gốc (`account.move.reversal`). Cách này chép nguyên số lượng hóa đơn (thử trên hóa đơn 7 thùng: credit note nháp 7 thùng), phải sửa tay thành số trả. Nháp đó cũng được tính vào số đã lập hóa đơn của đơn mua. Vì vậy script làm từ đơn mua: số lượng do Odoo tính theo phiếu trả.

Hóa đơn A đã trả đủ từ trước nên credit note để lại công nợ ròng âm: NCC nợ lại 475.632 đ, cấn trừ vào hóa đơn sau hoặc nhận hoàn tiền.

### Trả tiền NCC

*Register Payment* từ sổ *Bank* ra hóa đơn *Paid* ngay, vì bản Community không có đối soát sao kê: khi phương thức thanh toán chưa có tài khoản trung gian, `account.payment` tự lấy tài khoản *Outstanding Payments* để sinh bút toán (`addons/account/models/account_payment.py`, `create`).

## Ngoại lệ quy trình mua hàng

| Ngoại lệ | Xử lý nghiệp vụ | Thao tác trên Odoo | Đã kiểm ở bước |
| --- | --- | --- | --- |
| NCC giao thiếu, chờ giao bù | Nhận số thực giao, trả tiền phần đã nhận, phần thiếu chờ đợt sau | Phiếu nhập: sửa số lượng thực nhận, *Validate* > *Create Backorder*; *Create Bill* ra hóa đơn theo số đã nhận. Đợt sau nhận trên backorder rồi *Create Bill* lần nữa | 2 |
| NCC giao thiếu, hủy phần thiếu | Nhận số thực giao, không chờ phần thiếu, trả tiền phần đã nhận | Phiếu nhập: sửa số lượng thực nhận, *Validate* > *No Backorder*; *Create Bill* | 3 |
| Hàng lỗi hoặc cận date lúc nhận, đã nhập kho | Trả NCC, yêu cầu ghi giảm công nợ; đã trả tiền thì cấn trừ vào hóa đơn sau hoặc nhận hoàn tiền | Phiếu nhập: *Return*, điền số trả, kiểm lô, *Validate*; đơn mua: *Create Bill* ra vendor credit note, ghi ngày, *Confirm* | 4 |
| Hàng lỗi hoặc cận date lúc nhận, từ chối ngay | Không nhập phần bị từ chối, xử lý như giao thiếu. Odoo không tự chặn lô cận date khi nhận, nhân viên kho kiểm hạn dùng. Trang `/scan` cảnh báo lô dưới 70% và không nhận lô hết hạn ([barcode.md](barcode.md#trang-quét-trên-điện-thoại)) | Chỉ nhập số lượng đạt, *Validate* > *Create Backorder* (đổi hàng) hoặc *No Backorder* (không lấy nữa) | 2, 3 (cùng thao tác) |
| Hóa đơn NCC đến trước hàng | Chưa nhận hàng thì chưa ghi hóa đơn từ đơn mua, chờ nhận hàng | *Create Bill* bị Odoo từ chối; nhận hàng xong mới lập | 5 |
| NCC giao trễ | Theo dõi ngày dự kiến nhận, nhắc NCC, dời ngày hoặc hủy đơn | Đơn mua: *Expected Arrival* (`date_planned`); phiếu nhập quá *Scheduled Date* nằm ở mục *Late* của Receipts; đổi *Expected Arrival* khi NCC hẹn lại | Chỉ mô tả |
| Sai giá trên hóa đơn NCC | Đối chiếu giá hóa đơn với đơn mua; giá NCC đúng theo thỏa thuận thì ghi theo hóa đơn, không đúng thì yêu cầu NCC xuất lại | Sửa *Price* trên hóa đơn nháp trước khi *Confirm*; đã post thì *Reset to Draft* hoặc lập credit note | Chỉ mô tả |

## Kết quả

Chạy ngày 24/11/2026 trên macOS, Odoo 18.0-20260926, database nguồn `pl_moc` (dựng lại 18/11/2026, không thiếu module nào).

Mã dùng: `NCC01-0027` Dầu Ô-liu Pomace Olivoilà 750ML, thùng 6 chai, giá nhập 36.700 đ/chai, VAT 8%, hạn dùng 540 ngày. NCC: `NCC01` Wilmar, hạn thanh toán 30 ngày.

| Bước | Kết quả | Chứng từ | Chi tiết |
| --- | --- | --- | --- |
| 0. Module, seed | PASS | | Không cần cài thêm; `seed_import.py` 0 cảnh báo, 0 cài đặt và 0 sản phẩm phải sửa; *Bill Control* `receive`, 150 sản phẩm `receive` |
| 1. Ca chuẩn | PASS | `P00001`, `PL/IN/00001`, `BILL/2026/11/0001`, `PBNK1/2026/00001` | 10 thùng lô `LP2PA` vào `PL/Stock/Dãy A - Wilmar/A-03-1`; hóa đơn 10 thùng 2.378.160 đ, đến hạn 24/12/2026, *Paid*; công nợ 0 |
| 2. Giao thiếu, có backorder | PASS | `P00002`, `PL/IN/00002`, `BILL/2026/11/0002`; backorder `PL/IN/00003`, `BILL/2026/11/0003` | Nhận 6, hóa đơn 6 thùng (1.426.896 đ); backorder 4 thùng, hóa đơn 4 thùng (951.264 đ); tổng 10 |
| 3. Giao thiếu, không backorder | PASS | `P00003`, `PL/IN/00004`, `BILL/2026/11/0004` | Nhận 7, hóa đơn 7 thùng (1.664.712 đ), không move mở |
| 4. Trả hàng lỗi | PASS | `PL/OUT/00001`, `RBILL/2026/11/0001` | Trả 2 thùng lô `LP2PA`, tồn lô 10 còn 8; credit note 2 thùng 475.632 đ; công nợ ròng 2.378.160 - 475.632 - 2.378.160 = -475.632 đ |
| 5. Chưa nhận hàng | PASS | `P00004`, `PL/IN/00005` | *Create Bill* bị từ chối: "There is no invoiceable line. If a product has a control policy based on received quantity, please make sure that a quantity has been received." |

Chạy 3 lần liên tiếp đều PASS, mã thoát 0, ra cùng số chứng từ; sau mỗi lần không còn database `pl_p2p_check`.

Thử âm với `--method-purchase`: bước 0–1 PASS, bước 2 FAIL, mã thoát 1:

~~~text
FAIL: BILL/2026/11/0002 (P00002) lập 10 thùng, cần 6 thùng (đặt 10, đã nhận 6): hóa đơn không theo số lượng thực nhận
~~~

Thử riêng `seed_import.py` trên một bản nhân bản đã bị đổi sang *Ordered quantities* (cả setting lẫn 150 sản phẩm): script đưa về `receive` (1 cài đặt, 150 sản phẩm), chạy lần hai không sửa gì, 0 cảnh báo.

Cùng ngày, `check_o2c.py`, `check_fefo.py`, `check_route.py` trên `pl_moc` và `scripts/seminar3/check_flow.py` (mặc định nhân bản `phanlam_seminar3`) đều pass, mã thoát 0. Ba script đầu cũng pass trên bản nhân bản tạm của `pl_moc` đã chạy `seed_import.py` mới (đã xóa). `seed_import.py` mới chưa chạy lên `pl_moc` thật.

`check_flow.py` trên database seminar dựng lại từ `pl_moc` mới (`make_seminar_db.py`) thì FAIL ở bước xác nhận đơn bán ("reserved 0, mong đợi 30"). Không do thay đổi này: dựng từ `pl_moc` chưa chạy `seed_import.py` mới cũng FAIL y như vậy. Nguyên nhân: `pl_moc` mới có `pl_fefo_pick`, còn `phanlam_seminar3` hiện có thì không; lô của kịch bản hạn 30/04/2027, ngày 24/11/2026 chỉ còn khoảng 29% hạn dùng, dưới mức 60% của khách sạn nên không được giữ. `check_flow.py` chưa sửa; đừng chạy `make_seminar_db.py --force` khi chưa xử lý việc này.

## Duyệt đơn mua

Mọi đơn mua phải qua Giám đốc duyệt, kể cả đơn nhỏ. Cấu hình trong *Purchase > Configuration > Settings > Order Approval*, bật với ngưỡng 0: công ty để `po_double_validation = two_step`, `po_double_validation_amount = 0`. Khi xác nhận đơn, Odoo cho qua thẳng nếu tổng tiền nhỏ hơn ngưỡng hoặc người bấm có Purchase / Administrator (`purchase.order._approval_allowed`); ngưỡng 0 thì không đơn nào nhỏ hơn, nên chỉ còn điều kiện quyền.

| Tài khoản | Login | Quyền |
| --- | --- | --- |
| Giám đốc | `giam_doc` | Purchase / Administrator (quyền xem bán hàng, kho, hóa đơn: [phan_quyen.md](phan_quyen.md#vai-trò)) |
| NV mua hàng | `nv_mua_hang` | Purchase / User, Inventory / User (xem tồn và dự báo khi lập đơn). Không có Purchase / Administrator |

Luồng: NV mua hàng lập RFQ, bấm *Confirm Order*: đơn sang *To Approve*, chưa có phiếu nhập. NV mua hàng bấm *Approve Order* thì Odoo bỏ qua, đơn vẫn chờ. Giám đốc mở *Purchase > Orders > Requests for Quotation*, lọc *To Approve* (menu *Purchase Orders* chỉ hiện đơn đã duyệt), bấm *Approve Order* (đơn sang *Purchase Order*, sinh phiếu nhập) hoặc *Cancel*.

Module `pl_purchase_replenish` chặn thêm ba việc:

- **Số lượng âm hoặc bằng 0**: đơn mua số âm có tổng âm, nhỏ hơn mọi ngưỡng nên từng qua thẳng bước duyệt. Giờ số âm không lưu được, đơn có dòng bằng 0 không xác nhận được. Trả hàng thì dùng *Return* trên phiếu nhập. Đơn bán cũng chặn như vậy (`pl_credit_hold`).
- **Nhận quá số đặt**: *Validate* phiếu nhập báo lỗi khi tổng đã nhận của dòng đơn mua lớn hơn số đặt, tính cả các lần nhận trước. Hàng dư cần đơn mua riêng, để Giám đốc duyệt phần tăng thêm. Trả nhà cung cấp rồi nhận bù vẫn được.
- **Sửa tăng đơn đã duyệt**: NV mua hàng không tăng được số lượng, đơn giá, không bỏ chiết khấu, đổi sản phẩm hay thêm dòng. Cần mua thêm thì lập đơn mới để Giám đốc duyệt, hoặc nhờ Giám đốc sửa đơn cũ. Giảm số lượng, đổi ngày, ghi chú vẫn sửa được; đã giảm thì tăng lại cũng cần Giám đốc.

`scripts/setup_purchase.py --db <db>` ghi cấu hình và hai tài khoản; `rebuild_main_db.py` chạy nó ở bước 4 và kiểm lại ở bước 5. Mật khẩu hai tài khoản lấy từ `GIAM_DOC_PASSWORD`, `NV_MUA_HANG_PASSWORD` (xem `.env.example`). Chạy lại không đổi gì; tài khoản thừa nhóm thì bị ghi đè về đúng nhóm trên.

`check_p2p.py`, `check_o2c.py` lập đơn mua bằng admin. Admin có Purchase / Administrator nên đơn qua thẳng *Purchase Order*, hai script không phải sửa.

### Kiểm tra: `check_po_approval.py`

~~~bash
python3 scripts/check_po_approval.py          # nhân bản pl_moc thành pl_po_approval_check, xong thì xóa
python3 scripts/check_po_approval.py --keep   # giữ để xem trên giao diện
~~~

Trên bản nhân bản, admin đặt mật khẩu ngẫu nhiên cho hai tài khoản rồi script đăng nhập bằng chính họ, nên không cần mật khẩu thật và `pl_moc` không bị ghi gì.

| Bước | Làm gì | Kiểm tra |
| --- | --- | --- |
| 0. Cấu hình | Đọc công ty và nhóm quyền hai tài khoản | `two_step`, ngưỡng 0; đúng nhóm; NV mua hàng không có Purchase / Administrator |
| 1. NV xác nhận | NV mua hàng tạo đơn A 10 thùng, *Confirm Order*, rồi tự bấm *Approve Order* | `to approve`, chưa có phiếu nhập; tự duyệt không đổi trạng thái |
| 2. Giám đốc duyệt | Giám đốc *Approve Order* đơn A | `purchase`, đúng 1 phiếu nhập |
| 3. Giám đốc hủy | NV mua hàng xác nhận đơn B, Giám đốc *Cancel* | `cancel`, không có phiếu nhập |
| 4. Đơn rất nhỏ | NV mua hàng xác nhận đơn C: 1 đơn vị, đơn giá 1 đ | Vẫn `to approve` |

**Kết quả.** Chạy ngày 07/12/2026 trên macOS, Odoo 18.0-20260926, nguồn `pl_moc` sau khi chạy `setup_purchase.py` (đổi `one_step`, ngưỡng 5.000 sang `two_step`, ngưỡng 0; tạo hai tài khoản). Chạy `setup_purchase.py` lần hai không đổi gì. Sản phẩm: `NCC01-0010` Bơ Thực Vật Meizan 80g, thùng 60 hộp.

| Bước | Kết quả | Chứng từ | Chi tiết |
| --- | --- | --- | --- |
| 0. Cấu hình | PASS | | `two_step`, ngưỡng 0; `giam_doc`, `nv_mua_hang` đúng nhóm |
| 1. NV xác nhận | PASS | `P00001` | 600 hộp, 2.332.800 đ: `to approve`; NV mua hàng bấm *Approve Order* không đổi |
| 2. Giám đốc duyệt | PASS | `P00001`, `PL/IN/00001` | `purchase`, 1 phiếu nhập |
| 3. Giám đốc hủy | PASS | `P00002` | `to approve` rồi `cancel` |
| 4. Đơn rất nhỏ | PASS | `P00003` | 1 hộp, 1 đ: `to approve` |

Cùng ngày, trên `pl_moc` đã bật duyệt: `check_p2p.py`, `check_o2c.py`, `check_fefo.py`, `check_route.py` và `scripts/seminar3/check_flow.py` đều PASS, mã thoát 0, không phải sửa script nào. `rebuild_main_db.py --skip-swap` dựng `pl_moc_new` PASS bước 5, gồm ba điều kiện mới (duyệt đơn mua, nhóm của hai tài khoản); bản dựng thử đã xóa.

## Quy tắc tồn Min/Max

15 mã nhóm A có quy tắc tồn (`stock.warehouse.orderpoint`) tại `PL/Stock`. Số liệu ở `seed/demo/reorder_rules.csv`, do `gen_seed.py` sinh; `seed_import.py` tạo quy tắc từ file đó (nên `rebuild_main_db.py` dựng lại vẫn giữ, và kiểm lại ở bước 5).

**Công thức** (số lượng tính bằng đơn vị lẻ):

- Bán TB/ngày: giả định bằng lượng bán của mã trong ngày mốc (`don_ban.csv`, một ngày giao hàng điển hình), làm tròn lên số thùng chẵn.
- Lead time: *Delivery Lead Time* (`seller_ids.delay`) của giá nhập NCC, lấy từ cột `lead_time_ngay` của `nha_cung_cap.csv`, không đặt số riêng cho từng mã. `seed_import.py` cảnh báo nếu file quy tắc và `delay` lệch nhau.
- Min = bán TB/ngày × (lead time + 2 ngày an toàn).
- Max = Min + bán TB/ngày × 7 (một tuần giữa hai lần đặt).
- Bội số (`qty_multiple`) = số đơn vị một thùng (quy cách "Thùng N"); mã không có thùng thì 1. Max − Min = 7 ngày bán, luôn từ một thùng trở lên.

**Vì sao nhóm A.** Mã bán chạy chiếm phần lớn lượng xuất và hết hàng là mất đơn ngay, nên đáng theo dõi bằng quy tắc. Chọn theo số thùng bán trong ngày mốc: 2 mã đầu của mỗi NCC (đủ 6 NCC, mỗi NCC một lead time) rồi thêm 3 mã bán chạy tiếp theo, nên Wilmar có 5 mã. Mã chậm để NV mua hàng đặt theo kinh nghiệm, tránh màn hình gợi ý quá dài.

**Trigger Manual.** Odoo không tự sinh RFQ. NV mua hàng mở *Inventory > Operations > Procurement > Replenishment*: danh sách chỉ hiện quy tắc có dự báo dưới Min, cột *To Order* là số gợi ý. NV sửa *To Order* nếu cần (khuyến mãi, NCC giao thiếu lần trước...), bấm *Order* trên dòng (không bấm *Automate*, nút đó đổi quy tắc sang Auto): Odoo tạo RFQ nháp cho NCC của sản phẩm (gộp vào RFQ nháp đang mở của NCC đó nếu có). NV *Confirm Order*, đơn chờ Giám đốc duyệt như mọi đơn mua (mục [Duyệt đơn mua](#duyệt-đơn-mua)). Odoo 18 chỉ cho Inventory / Administrator vào màn hình này và chỉ cho Purchase / User đọc quy tắc, nên module `custom_addons/pl_purchase_replenish` cho Purchase / User đọc, sửa, tạo quy tắc (không xóa) và thấy menu *Replenishment*. NV mua hàng vẫn không có Inventory / Administrator.

**Số cần đặt của Odoo 18** (`_get_qty_to_order`): khi dự báo < Min, cần = Max − dự báo, rồi làm tròn theo bội số. Khi Max khác 0, Odoo làm tròn **xuống** (không vượt Max), không phải lên: cần 481 hộp, bội số 4 thì gợi ý 480. Vì Max − Min ≥ một thùng nên sau khi đặt tồn dự báo vẫn không dưới Min. Khi dự báo đã là số thùng chẵn thì hai cách làm tròn ra cùng số.

**Nối với FEFO.** Hàng nhập về còn ít nhất 70% hạn dùng (như lô mới nhất trong seed); khách khó nhất (khách sạn, căn tin) cần còn 60% lúc giao, nên một lô bán được cho mọi khách trong 10% hạn dùng đầu tiên kể từ lúc nhập. Max đủ bán lead time + 9 ngày (11–16 ngày), mã nhóm A hạn dùng ngắn nhất là Pepsi 2L (270 ngày, 10% = 27 ngày), nên lô nhập theo Max bán hết trước khi thành cận date với khách nào. `gen_seed.py` kiểm điều này cho từng mã (dòng "Max bán hết trước khi lô nhập ... xuống dưới 60% hạn dùng"). Đổi lead time, Max hay thêm mã hạn dùng ngắn thì xem lại dòng đó trước.

**Tồn đầu kỳ.** Tồn đầu kỳ của mỗi mã nhóm A không dưới Min, để *Replenishment* trống khi mới dựng database (báo giá trong seed chưa xác nhận nên chưa trừ dự báo). Seed cũ chỉ có khoảng một ngày bán cộng vài thùng, nên cả 15 mã đều được `gen_seed.py` bù vào lô thường mới nhất, tổng thêm 17.492 đơn vị ([seed_data.md](seed_data.md#tồn-kho)).

| Mã | Tên | NCC | Bán TB/ngày | Lead time (ngày) | Min | Max | Bội số |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `NCC01-0054` | Nước Mắm Nhỉ Cá Cơm 25° Đạm Chai Pet 500ml (6) | Wilmar | 90 | 3 | 450 | 1.080 | 6 |
| `NCC01-0084` | Bún Tươi Meizan 300G (24) | Wilmar | 360 | 3 | 1.800 | 4.320 | 24 |
| `NCC01-0154` | Neptune gạo thơm dẻo - Đặc biệt ST25 Plus 5kg (5) | Wilmar | 170 | 3 | 850 | 2.040 | 5 |
| `NCC01-0172` | Nước Rửa Chén Power100 Tiết Kiệm Hương Trà Xanh Lô Hội 3.5KG (4) | Wilmar | 260 | 3 | 1.300 | 3.120 | 4 |
| `NCC01-0177` | Nước Rửa Chén Power100 Super Saving Hương Chanh 3.3kg (4) | Wilmar | 68 | 3 | 340 | 816 | 4 |
| `NCC02-0002` | Aquafina Chai nhựa 1500x12 | PepsiCo | 564 | 2 | 2.256 | 6.204 | 12 |
| `NCC02-0049` | Pepsi Chai nhựa 2000x6 lốc 6 | PepsiCo | 90 | 2 | 360 | 990 | 6 |
| `NCC03-0002` | Bột ngọt AJI-NO-MOTO 1KGR17 - Hạt Nhỏ - (15 gói/thùng) | Ajinomoto | 120 | 4 | 720 | 1.560 | 15 |
| `NCC03-0015` | Xốt Mè RANG AJI - Xốt 1.04KG5 - (8 Chai/thùng) | Ajinomoto | 80 | 4 | 480 | 1.040 | 8 |
| `NCC04-0064` | RAID - NHANG MUOI HUONG OAI HUONG 10KHOANH (72 Hop/ thung) | DKSH | 864 | 5 | 6.048 | 12.096 | 72 |
| `NCC04-0301` | NIVEA SNM PEARL & BEAUTY 50ML (15Chai/Thung) | DKSH | 195 | 5 | 1.365 | 2.730 | 15 |
| `NCC05-0009` | TP MAM NEM NGON PHA SAN 1130G x 12PET | Marico | 768 | 4 | 4.608 | 9.984 | 12 |
| `NCC05-0056` | OLIV DG CK BONG BENH 1L x12 | Marico | 120 | 4 | 720 | 1.560 | 12 |
| `NCC06-0023` | PIN ENERGIZER AAAA E96 BP2 | Energizer (pin) | 108 | 7 | 972 | 1.728 | 12 |
| `NCC06-0035` | PIN EVEREADY HEAVY DUTY AAA 1012 SW4 | Energizer (pin) | 96 | 7 | 864 | 1.536 | 12 |

### Kiểm tra: `check_reorder.py`

~~~bash
python3 scripts/check_reorder.py          # nhân bản pl_moc thành pl_reorder_check, xong thì xóa
python3 scripts/check_reorder.py --keep   # giữ để xem trên giao diện
~~~

| Bước | Làm gì | Kiểm tra |
| --- | --- | --- |
| 0. Chuẩn bị | Đọc 15 quy tắc; cài `pl_purchase_replenish` trên bản nhân bản nếu nguồn thiếu; đặt mật khẩu ngẫu nhiên cho `nv_mua_hang`, `giam_doc` trên bản nhân bản. Chọn quy tắc có Min nhỏ nhất | Mỗi dòng CSV đúng một quy tắc *Manual* tại `PL/Stock`, đúng Min, Max, bội số; lead time = `seller_ids.delay`; sản phẩm có route *Buy*; duyệt đơn mua đang bật |
| a. Bán | Admin xác nhận đơn bán vừa đủ số thùng để dự báo dưới Min | Dự báo giảm đúng số bán, dưới Min |
| b. Số cần đặt | Đọc `qty_to_order`; rồi bán thêm 1 đơn vị lẻ | `qty_to_order` = Max − dự báo, làm tròn lên bội số. Sau đơn lẻ: Odoo làm tròn xuống (không vượt Max), dự báo + số đặt vẫn ≥ Min |
| c. RFQ | Đăng nhập `nv_mua_hang`, đọc quy tắc, gọi `action_replenish` | Đúng 1 RFQ nháp mới, NCC của sản phẩm, đúng số lượng; quy tắc còn cần 0 |
| d. Xác nhận | `nv_mua_hang` *Confirm Order* RFQ đó | `to approve`, chưa có phiếu nhập |

Tên trường, phương thức của Odoo 18 đúng như mô tả ban đầu: `product_min_qty`, `product_max_qty`, `qty_multiple`, `trigger` (`auto`/`manual`), `qty_to_order` (trường tính, không lưu; số NV sửa nằm ở `qty_to_order_manual`), `action_replenish`. *Delivery Lead Time* là `product.supplierinfo.delay`.

**Kết quả.** Chạy ngày 07/12/2026 trên macOS, Odoo 18.0-20260926. `pl_moc` dựng lại bằng `rebuild_main_db.py --yes` từ seed mới (`seed_import.py` 0 cảnh báo, bước 5 PASS gồm lead time của 150 giá nhập NCC, 15 quy tắc khớp CSV, 0 quy tắc cần đặt). Bản cũ là `pl_moc_old_20261207_1541`, backup `backups/pl_moc_20261207_154126`; `setup_portal.py` chạy lại để có `portal_api`.

| Bước | Kết quả | Chứng từ | Chi tiết |
| --- | --- | --- | --- |
| 0. Chuẩn bị | PASS | | 15 quy tắc khớp CSV; chưa quy tắc nào cần đặt. Chọn `NCC01-0177` Nước rửa chén Power100 3.3kg: Min 340, Max 816, bội số 4, Wilmar, lead time 3 ngày, dự báo 340 |
| a. Bán | PASS | `S00082` | Bán 4: dự báo 340 → 336 < Min |
| b. Số cần đặt | PASS | `S00083` | 816 − 336 = 480 = 120 thùng. Bán thêm 1: cần 481, làm tròn lên là 484 (vượt Max), Odoo gợi ý 480 |
| c. RFQ | PASS | `P00001` | RFQ nháp, Wilmar, 480, nguồn `OP/00005`; quy tắc còn cần 0 |
| d. Xác nhận | PASS | `P00001` | `to approve` |

Cùng ngày trên `pl_moc` mới: `check_po_approval.py`, `check_p2p.py`, `check_o2c.py`, `check_fefo.py`, `check_route.py` và `scripts/seminar3/check_flow.py` đều PASS, mã thoát 0.

## Giới hạn

- `check_p2p.py` chạy qua XML-RPC bằng tài khoản admin, không qua giao diện; quyền của nhân viên kho, kế toán chưa được thử. Quyền mua hàng (NV mua hàng, Giám đốc) do `check_po_approval.py` kiểm. Script tự ghi hạn thanh toán vào đơn mua, vì trên giao diện trường này do `onchange_partner_id` điền.
- Một NCC, một mã hàng. Đơn nhiều dòng, giao dư, trả hàng nhiều lần chưa thử.
- Nhận một bước thẳng vào `PL/Stock`, như cấu hình của `pl_moc`. Nhận hai bước do `check_flow.py` kiểm.
- Hóa đơn B, C và credit note của A để ngỏ: chưa thử cấn trừ credit note vào hóa đơn khác hay nhận hoàn tiền.
- Chưa kiểm bút toán kho (1560, 1510) của phiếu trả và credit note, chỉ kiểm công nợ phải trả.
- Hóa đơn, credit note ghi ngày chạy script, không phải ngày mốc.
- Giao trễ và sai giá trên hóa đơn chỉ mô tả, chưa có bước kiểm.
- 3-way matching (*module_account_3way_match*) là tính năng Enterprise, Community không có.
- Lệnh PowerShell chưa chạy thử trên Windows.
