# Kiểm tra quét mã vạch trên `pl_moc` (giai đoạn 1)

Ngày kiểm: 2026-12-05, nhánh `fix/route-vendor-return`, image `odoo:18.0-20260926`. Giai đoạn này chỉ đọc: truy vấn `SELECT` vào `pl_moc`, đọc code trong container `odoo` và trong `oca/`, không ghi gì vào database hay repo (trừ file này). `pl_moc` hiện không có phiếu kho nào (`stock_picking` rỗng), nên các kết luận về màn hình quét lấy từ code, chưa chạy thử trên giao diện. Chạy thử để ở giai đoạn 2 (`check_barcode.py`).

Ký hiệu đường dẫn:

- `core/...` = `/usr/lib/python3/dist-packages/odoo/addons/...` trong container `odoo`.
- `oca/...` = thư mục `oca/` của repo, mount vào container tại `/mnt/oca`. Submodule `oca/stock-logistics-barcode` đang ở commit `4ad589d` (nhánh `18.0`, 2026-10-13).

## Tóm tắt

- "Module barcode" của nhóm thực chất là module OCA `stock_barcodes` (tác giả Tecnativa, OCA), cộng với hai module nhóm tự viết là `pl_barcode_camera` và `pl_product_barcode`. Module Enterprise `stock_barcode` không có trong image, Odoo ghi trạng thái `uninstallable`.
- Odoo Community core không quét được trên phiếu nhập, phiếu xuất hay kiểm kê. Module `barcodes` của core chỉ có hạ tầng nghe máy quét, và không model nào của `stock` dùng hạ tầng đó.
- Dữ liệu đã có mã: 150/150 sản phẩm, 146/146 quy cách thùng, 247/247 vị trí nội bộ, 8/8 loại thao tác. Lô không có trường barcode riêng, nên mã quét của lô chính là số lô. 377 lô chỉ có 291 số lô khác nhau, tức một số lô dùng chung cho nhiều sản phẩm.
- `stock_barcodes` có đủ màn hình quét cho nhập, xuất, nội bộ và kiểm kê, nhưng bộ tùy chọn mặc định đang gán trên `pl_moc` không cho quét đúng thứ tự **vị trí → sản phẩm → lô**. Cụ thể: phiếu xuất không nhận mã sản phẩm và mã lô, phiếu nhập không nhận mã ô kệ, kiểm kê không nhận mã ô kệ. Ngoại lệ "quét nhầm lô" chỉ bị chặn khi tùy chọn lô bật `forced`, mà hiện đang tắt. Cả bốn điểm này sửa được bằng cấu hình, không phải viết code.

## 1. Module liên quan barcode trên `pl_moc`

Truy vấn `ir_module_module` (tên có `barcode`, cùng các module phụ thuộc):

| Module | Trạng thái | Phiên bản | Nguồn | Vai trò |
| --- | --- | --- | --- | --- |
| `barcodes` | installed | 18.0.2.0 | Odoo core | Dịch vụ nghe máy quét (JS), mixin `barcodes.barcode_events_mixin`, bộ quy tắc mã (nomenclature) |
| `barcodes_gs1_nomenclature` | installed | 18.0.1.0 | Odoo core | Bộ quy tắc GS1, `stock` phụ thuộc module này |
| `stock_barcodes` | installed | 18.0.1.6.0 | OCA stock-logistics-barcode | App **Barcodes**: màn hình quét cho phiếu và kiểm kê |
| `stock_move_line_qty_picked` | installed | 18.0.1.4.0 | OCA stock-logistics-workflow | Phụ thuộc của `stock_barcodes` |
| `web_widget_numeric_step` | installed | 18.0.1.0.2 | OCA web | Phụ thuộc của `stock_barcodes` |
| `pl_barcode_camera` | installed | 18.0.1.0.0 | nhóm, `custom_addons/` | Nút camera trong màn hình quét của `stock_barcodes` |
| `pl_product_barcode` | installed | 18.0.1.0.0 | nhóm, `custom_addons/` | Nút *Generate Barcode* sinh EAN-13 tiền tố `200` |
| `stock_barcode` | **uninstallable** | | Enterprise | Không có source trong image (`core/stock_barcode` không tồn tại) |
| `barcode_action`, `barcodes_generator_abstract`, `barcodes_generator_product`, `product_multi_barcode`, `stock_picking_product_barcode_report` (+ `_secondary_unit`) | uninstalled | | OCA, có trong addons_path | Không dùng |

Module "barcode" mà nhóm nhắc đến là `stock_barcodes`. Bằng chứng: `scripts/rebuild_main_db.py:48` cài `"stock_barcodes", "pl_barcode_camera", "pl_product_barcode"`; `config/odoo.conf` có `/mnt/oca/stock-logistics-barcode` trong `addons_path`; `.gitmodules` trỏ `oca/stock-logistics-barcode` tới nhánh `18.0`; `docs/odoo_version.md:18` ghi lý do chọn Odoo 18 là để có `stock_barcodes`. Repo không có `requirements.txt`, còn `docker-compose.yml` chỉ mount `custom_addons/` và `oca/`, không cài gì thêm.

## 2. Dữ liệu đã có mã vạch chưa

| Đối tượng | Tổng | Có mã | Không có mã | Ghi chú, bằng chứng |
| --- | --- | --- | --- | --- |
| `product.product` (đang dùng) | 150 | 150 | 0 | Tất cả là hàng lưu kho, theo dõi lô. Mã EAN-13 tiền tố `299`, ví dụ `NCC01-0010` → `2990000000101`. Nguồn: cột `ma_vach_le` trong `seed/demo/san_pham.csv`, nạp tại `scripts/seed_import.py:383` |
| `product.packaging` (thùng) | 146 | 146 | 0 | Tiền tố `298`, ví dụ `2980000000102`. Nguồn: `ma_vach_thung`, `scripts/seed_import.py:409` |
| `stock.location` nội bộ (kho `PL`) | 247 | 247 | 0 | `PL/Stock` → `WHSTOCK`, dãy → `PL-A`..., ô → `A-01-1`... Nguồn: `ma_vi_tri` trong `seed/demo/vi_tri.csv`, `scripts/seed_import.py:286` |
| `stock.location` khác (view, supplier, customer, inventory, production) | 9 | 0 | 9 | Không cần quét |
| `stock.picking.type` | 8 | 8 | 0 | `PLIN`, `PLOUT`, `PLINT`, `PLPICK`... Odoo tự sinh khi tạo kho. Chỉ 3 loại đang bật: Receipts, Delivery Orders, Internal Transfers |
| `stock.lot` | 377 | không có cột `barcode` | | Xem bên dưới |
| `stock.quant` nội bộ, số lượng > 0 | 377 | | | Tất cả nằm ở ô kệ, không quant nào ở `PL/Stock` gốc |
| `stock.package.type` | 0 | 0 | 0 | Không dùng |
| `stock.barcodes.action` | 5 | 0 | 5 | Các nút menu của app Barcodes chưa có mã. Chỉ cần nếu muốn quét để mở menu |

**Lô.** `information_schema.columns` không có cột `barcode` nào trên `stock_lot`. Cột có `barcode` chỉ nằm trên `product_product`, `product_packaging`, `stock_location`, `stock_picking_type`, `stock_package_type`, `res_partner` và các bảng của `stock_barcodes`. Lô được nhận ra theo **số lô** (`name`):

- `stock_barcodes` tìm lô theo `[("name", "=", barcode)]`, cộng thêm sản phẩm nếu đã quét sản phẩm trước (`oca/stock-logistics-barcode/stock_barcodes/wizard/stock_barcodes_read.py:305-309`).
- Nhãn lô của core in số lô dưới dạng Code128 (`core/stock/report/report_lot_barcode.xml:38`). Khi bật nhóm *Print GS1* thì in DataMatrix `01<GTIN>10<lô>` (dòng 24-34).
- 377 lô chỉ có 291 số lô khác nhau, ví dụ `L260717` có ở 3 sản phẩm. Quét lô trước sản phẩm sẽ báo *"More than one lot found / Scan product before"* (`stock_barcodes_read.py:355`). Vì vậy phải quét sản phẩm trước lô. Upstream 18.0 đã có commit `8acbb84` *"Read the lot in stock when several products share its name"*, bản đang ghim chưa có.

**Bộ quy tắc mã.** Công ty dùng *Default Nomenclature* (`res_company.nomenclature_id = 1`), không dùng GS1. Quy tắc `Product Barcodes` có pattern `.*`, nên mọi chuỗi đều được coi là mã sản phẩm. Các mã `A-01-1`, `L260717` không đụng quy tắc vị trí (`414`), lô (`10`) hay mã cân (`21`).

## 3. Màn hình nào nhận mã quét

### 3a. Odoo 18 Community core (không có `stock_barcodes`)

| Màn hình | Nhận mã quét? | Bằng chứng |
| --- | --- | --- |
| Phiếu nhập, phiếu xuất (form `stock.picking`) | **Không** | Trong `core/`, `grep on_barcode_scanned\|barcode_handler\|barcode_events_mixin` ra `barcodes/*`, `event/`, `hr_attendance/`, `point_of_sale/`, `pos_self_order/`, và `stock/models/stock_quant.py`. Riêng `stock_quant.py` chỉ chứa hàm *sinh* mã GS1 (`_get_gs1_barcode`, dòng 1378), không có hàm nhận mã. Không model nào ngoài `barcodes` kế thừa `barcodes.barcode_events_mixin` |
| Kiểm kê (danh sách `stock.quant`, *Physical Inventory*) | **Không** | Như trên. `core/stock/static/src` chỉ có `client_actions/multi_print.js` nhắc tới barcode, là màn hình in |
| Ô Many2one sản phẩm, vị trí trên dòng phiếu | Gõ mã thì tìm ra | `core/product/models/product_product.py:553-618` tìm sản phẩm theo `barcode`; `core/stock/models/stock_location.py:22` có `_rec_names_search = ['complete_name', 'barcode']`. Máy quét chỉ đóng vai bàn phím: không kiểm tra, không tăng số lượng, không có âm báo |
| Lệnh quét chung | Chỉ mã lệnh `OBT…`, `OCD…` (lưu, trang sau…) | `core/barcodes/static/src/barcode_handlers.js:62-96` |
| Cài đặt Inventory > Barcode | Là nút nâng cấp lên Enterprise | `core/stock/views/res_config_settings_views.xml:48` (`module_stock_barcode`, `widget="upgrade_boolean"`), `core/stock/models/stock_picking.py:416` (`action_redirect_to_barcode_installation`) |

Mixin core định nghĩa trường `_barcode_scanned` và hàm `on_barcode_scanned` để model khác cài đặt (`core/barcodes/models/barcode_events_mixin.py`). `stock` không cài đặt hàm này.

### 3b. Với OCA `stock_barcodes` (đã cài trên `pl_moc`)

Wizard `wiz.stock.barcodes.read` kế thừa mixin core (`stock_barcodes/wizard/stock_barcodes_read.py:15-16`). Ba màn hình con:

- `wiz.stock.barcodes.read.picking`: nhập, xuất, nội bộ. Mở bằng nút *Scan barcodes* trên phiếu (`stock_barcodes/models/stock_picking.py:34`).
- `wiz.stock.barcodes.read.inventory`: kiểm kê. *Apply* mở wizard điều chỉnh tồn của core (`stock_barcodes_read_inventory.py:216`).
- `pl_barcode_camera`: thêm nút camera, mã đọc được đi vào cùng luồng trên.

Mỗi lần quét, wizard chỉ thử những tùy chọn có `to_scan = True` **và** cùng `step` với bước hiện tại (`stock_barcodes_read.py:486-488`). Bước hiện tại là `step` của trường bắt buộc đầu tiên còn trống (`stock_barcodes_read.py:955-965`). Khi chọn chế độ có hướng dẫn (`barcode_guided_mode = guided`), tùy chọn có `forced = True` mới từ chối giá trị khác dòng đang làm. Help của trường ghi *"Guided mode: reject a value different from the one of the pending move"* (`stock_barcodes/models/stock_barcodes_option.py:226`); thông báo *"Wrong lot"* ở `stock_barcodes_read.py:658`.

Cấu hình trên `pl_moc` (bảng `stock_barcodes_option`, giống hệt dữ liệu mặc định `stock_barcodes/data/stock_barcodes_option.xml`):

| Màn hình | Nhóm tùy chọn (gán cho loại thao tác) | Vị trí / ô kệ | Sản phẩm | Lô | Từ chối lô sai | Kết luận theo code |
| --- | --- | --- | --- | --- | --- | --- |
| Phiếu nhập | *Picking IN options* (Receipts) | Đích `location_dest_id`: `to_scan` nhưng `step = 1`, còn các trường khác `step` trống (0), nên không bao giờ tới bước 1. Ô kệ lấy mặc định của phiếu (`PL/Stock`) | quét được | chỉ lô **đã có**, vì `create_lot` tắt; lô mới không quét được | không áp dụng | Quét sản phẩm + lô cũ được, **không** quét ô kệ đích, **không** tạo lô mới khi quét |
| Phiếu xuất | *Picking OUT options* (Delivery Orders), chế độ hướng dẫn | Nguồn: `to_scan = False`, `forced = True`, điền sẵn ô đã giữ | `to_scan = False` (xml dòng 36-51) | `to_scan = False`, `forced = False` (xml dòng 53-67) | **không** | Bước 1 chỉ nhận mã kiện (`package_id`). Quét mã sản phẩm sẽ báo *"Barcode not found with this screen values"* (`stock_barcodes_read.py:518`) |
| Nội bộ | *Picking Internal options* | Nguồn `to_scan = False`; đích `to_scan = True` (bước 3) | `to_scan = False` | `to_scan = False` | không | Như phiếu xuất: chỉ quét được kiện và ô đích |
| Kiểm kê | *Inventory options* | `to_scan = False`, điền sẵn | quét được (bước 2) | quét được (bước 2) | không áp dụng | Quét sản phẩm + lô được, nhưng vị trí mặc định là kho gốc, **không** quét được ô kệ. Đếm sai chỗ vì tồn thật nằm ở ô |

Những kiểm tra đã có sẵn trong code, dùng được khi sửa cấu hình:

| Kiểm tra | Vị trí code |
| --- | --- |
| Sai sản phẩm so với dòng đang làm (chế độ hướng dẫn) | `stock_barcodes_read.py:650`, `stock_barcodes_read_picking.py:432` |
| Sai lô, cần `forced` trên tùy chọn lô | `stock_barcodes_read.py:658` |
| Lô không có tồn ở vị trí đang quét | `stock_barcodes_read.py:338` |
| Sản phẩm không có trong phiếu | `stock_barcodes_read_picking.py:910` |
| Số lượng vượt tồn tại vị trí | `stock_barcodes_read_picking.py:926` |
| Tự chọn lô theo chiến lược xuất (FEFO) khi bật `auto_lot` | `stock_barcodes_read_picking.py:940-967`, 976-981 |
| Tạo lô mới khi nhập (`create_lot` + `lot_name`) | `stock_barcodes_read.py:299-303`, 1104-1120 |
| Validate từ app Barcodes đi qua `button_validate`, nên `pl_fefo_pick` vẫn chặn lô dưới mức hạn dùng của khách | `stock_barcodes_read_picking.py:1289-1293`, `custom_addons/pl_fefo_pick/models/stock_picking.py:16-19` |

Nếu chỉ bật quét lô cho phiếu xuất mà không bật `forced`, quét một lô khác lô đã giữ nhưng vẫn có tồn ở ô đó thì **không** bị từ chối: wizard tạo dòng mới với lô vừa quét (`stock_barcodes_read_picking.py:554-617`). Lô đó chỉ bị chặn lúc Validate, và chỉ khi không đạt hạn dùng tối thiểu của khách (`pl_fefo_pick`). Muốn bắt ngoại lệ "quét nhầm lô" ngay khi quét thì phải bật `forced` cho lô.

**Gọi qua XML-RPC.** Test của OCA giả lập một lần quét bằng cách ghi `_barcode_scanned` rồi gọi `dummy_on_barcode_scanned()` (`stock_barcodes/tests/common.py:543-548`). Hàm `dummy_on_barcode_scanned` (`stock_barcodes_read.py:590`) và `action_barcode_scan` (`models/stock_picking.py:34`) là hàm public, nên `check_barcode.py` có thể quét qua XML-RPC: ghi trường `barcode` rồi gọi `dummy_on_barcode_scanned`, đọc `message_type`/`message`.

## 4. In nhãn mã vạch trên Community

Truy vấn `ir_act_report_xml` trên `pl_moc`, tất cả đều có sẵn:

| Đối tượng | Report (xmlid) | Định dạng | Mã in ra | Mở từ |
| --- | --- | --- | --- | --- |
| Sản phẩm | `product.report_product_template_label_2x7`, `_4x7`, `_4x12`, `_4x12_noprice`, `_dymo`; `stock.label_product_product` (ZPL) | PDF / ZPL | `barcode` của sản phẩm | Nút *Print Labels* trên sản phẩm (wizard `core/product/wizard/product_label_layout.py:42-46`) |
| Quy cách thùng | `product.report_product_packaging`, `stock.label_product_packaging` | PDF / ZPL | `barcode` của quy cách | Menu *Print* trên quy cách |
| Lô | `stock.action_report_lot_label` (`stock.report_lot_label`), `stock.label_lot_template` (ZPL) | PDF / ZPL | Số lô dạng Code128, hoặc DataMatrix GS1 nếu bật | Menu *Print* trên lô (`core/stock/report/report_lot_barcode.xml`) |
| Vị trí / ô kệ | `stock.action_report_location_barcode` | PDF | `barcode` của vị trí | Menu *Print* trên danh sách vị trí (`core/stock/report/report_location_barcode.xml:5-45`) |
| Loại thao tác | `stock.action_report_picking_type_label`, `stock.label_picking_type` | PDF / ZPL | `PLIN`, `PLOUT`... | Menu *Print* trên Operation Types |
| Kiện | `stock.action_report_quant_package_barcode`, `_small`, `stock.label_package_template` | PDF / ZPL | Tên kiện | Menu *Print* trên Packages |
| Nút lệnh app Barcodes | `stock_barcodes.action_report_barcode_actions` | PDF | `barcode` của action (hiện đang trống) | Inventory > Configuration > Barcodes |

Không cần thêm module nào để in nhãn cho sản phẩm, lô, vị trí.

## 5. Phương án

| | (a) Chỉ dùng Community core | (b) OCA `stock_barcodes` (đã cài), sửa cấu hình | (c) Module tự viết `pl_barcode_scan` |
| --- | --- | --- | --- |
| Làm gì | Không cài thêm. In nhãn sản phẩm, lô, ô kệ (mục 4). Khi làm phiếu, gõ hoặc quét mã vào ô sản phẩm, lô, vị trí trên dòng phiếu | Dùng app Barcodes đã cài. Script `scripts/` sửa 4 nhóm tùy chọn: IN cho quét ô đích, bật `create_lot` và tùy chọn `lot_name`; OUT cho quét ô nguồn → sản phẩm → lô, bật `forced` cho lô và ô; INT tương tự; kiểm kê cho quét ô kệ. Đưa vào `rebuild_main_db.py` bước 4 để dựng lại DB vẫn còn. Tùy chọn thêm: nâng submodule lên đầu nhánh 18.0 (49 commit mới, có sửa lô trùng tên và module `stock_barcodes_picking_batch` cho batch theo tuyến) | Wizard trên `stock.picking`: quét vị trí → sản phẩm → lô, so với dòng đã giữ, báo lỗi nếu sai lô, tăng `quantity`/`picked`. Thêm wizard kiểm kê theo ô. Phải viết view, JS (hoặc dùng mixin core), và test |
| Công sức | Rất thấp, không code | Thấp: 1 script cấu hình (~100 dòng) + `check_barcode.py`. Nâng submodule thêm khoảng nửa ngày chạy lại các check | Cao: 2–4 ngày cho module, view, test, cộng `check_barcode.py` |
| Rủi ro | Không có kiểm tra nào khi quét; thầy dễ coi là "không có barcode" | Hành vi tùy chọn phải kiểm bằng chạy thử (bảng 3b là đọc code). `forced` cho ô nguồn có thể chặn khi FEFO giữ hàng ở nhiều ô. Nếu nâng submodule thì có thể đổi hành vi, phải `-u` và chạy lại toàn bộ check. Không sửa code `pl_fefo_pick`, `pl_delivery_route` | Làm lại thứ OCA đã có; dễ lỗi ở số lượng, lô trùng tên, nhiều ô. Phải tự giữ tương thích với `pl_fefo_pick` |
| Demo được | In nhãn; tìm sản phẩm/ô theo mã khi gõ vào ô; chặn lô không đạt lúc Validate (đã có từ `pl_fefo_pick`) | Nhập: quét ô kệ → sản phẩm → số lô mới → số lượng. Xuất: quét ô → sản phẩm → lô, quét nhầm lô báo *"Wrong lot"*, lô không đạt hạn bị `pl_fefo_pick` chặn khi Validate. Kiểm kê: quét ô → sản phẩm → lô → số đếm → Apply. Có âm báo, quét bằng camera (`pl_barcode_camera`) hoặc app điện thoại làm bàn phím | Như (b), thông báo tiếng Việt theo đúng BPMN, giao diện tự chọn |
| Bám BPMN nhập kho | Một phần: không có bước quét bắt buộc | **Có**, nếu bật quét ô đích và tạo lô | Có |
| Bám BPMN xuất kho (FEFO, quét nhầm lô) | Không có ngoại lệ "quét nhầm lô" lúc quét | **Có**: `forced` cho lô → *"Wrong lot"* ngay lúc quét; lô cận date bị chặn lúc Validate | Có |
| Bám BPMN kiểm kê | Kiểm kê tay trên danh sách quant, không quét | **Có**, nếu bật quét ô kệ | Có, nếu viết thêm wizard kiểm kê |

Ghi chú:

- Repo không có file BPMN kho, nên cột "bám BPMN" dựa trên các bước nêu trong yêu cầu: nhập có quét vị trí/lô, xuất FEFO có quét lô, quét nhầm lô bị từ chối, kiểm kê.
- Không phương án nào cần module Enterprise hay Odoo Online/Odoo.sh. (b) và (c) đều không đụng `phanlam_seminar3`, `phanlam_seminar3_clean`, và không sửa logic `pl_fefo_pick`, `pl_delivery_route`.
- Dữ liệu mã cho sản phẩm, thùng, ô kệ đã có đủ trong seed (mục 2). Giai đoạn 2 không cần điền mã cho các đối tượng này. Phần cần đưa vào seed hoặc script dựng lại là **cấu hình tùy chọn quét** (và mã cho 5 nút lệnh nếu muốn quét để mở menu).

**Đề xuất: (b)**, giữ submodule ở commit đang ghim trong lần đầu. Phương án này ít việc nhất, đủ cả ba luồng nhập, xuất, kiểm kê cùng ngoại lệ quét nhầm lô, và kiểm được qua XML-RPC theo cách test OCA đang làm. Nâng submodule lên đầu nhánh 18.0 để thành bước riêng nếu chạy thử gặp lỗi lô trùng tên.

## Lệnh đã chạy (chỉ đọc)

~~~bash
docker compose exec -T db psql -U odoo -d pl_moc -c "select name, state, latest_version, author from ir_module_module where name ilike '%barcode%' ..."
docker compose exec -T db psql -U odoo -d pl_moc -c "select pt.type, pt.is_storable, pt.tracking, count(*), count(pp.barcode) from product_product pp join product_template pt ... group by 1,2,3"
docker compose exec -T db psql -U odoo -d pl_moc -c "select l.usage, count(*), count(l.barcode) from stock_location l where l.active group by 1"
docker compose exec -T db psql -U odoo -d pl_moc -c "select table_name, column_name from information_schema.columns where column_name ilike '%barcode%'"
docker compose exec -T db psql -U odoo -d pl_moc -c "select g.code, o.field_name, o.step, o.forced, o.to_scan, o.required from stock_barcodes_option o join stock_barcodes_option_group g ..."
docker compose exec -T db psql -U odoo -d pl_moc -c "select ... from ir_act_report_xml r left join ir_model_data d ... where report_name ilike any(array['%label%','%barcode%'])"
docker compose exec -T odoo bash -c "cd /usr/lib/python3/dist-packages/odoo/addons && grep -rln 'on_barcode_scanned\|barcode_handler\|barcode_events_mixin' ."
gh api repos/OCA/stock-logistics-barcode/compare/4ad589d...18.0
~~~

Nguồn OCA: <https://github.com/OCA/stock-logistics-barcode/tree/18.0>. Đầu nhánh `18.0` lúc kiểm là `9060d16`. Các module 18.0 hiện có: `stock_barcodes`, `stock_barcodes_picking_batch`, `product_multi_barcode`, `barcodes_generator_abstract`, `barcodes_generator_product`, `stock_picking_product_barcode_report` (+ `_secondary_unit`), `web_ir_actions_client_scan`. `stock_barcodes_gs1`, `stock_barcodes_gs1_expiry` và `stock_barcodes_automatic_entry` mới là PR chưa merge (#729, #730, #763).

## Giai đoạn 2: kết quả

Phương án đã chọn: **(b)**, quét bằng iPhone qua HTTPS trong mạng Wi-Fi. Làm trên nhánh `feature/barcode` (tách từ `origin/main`), chưa push.

**Backup trước khi ghi vào `pl_moc`:** `backups/pl_moc_20261205_140926` (`db.dump` 5,9 MB, `filestore.tar` 11,9 MB), tạo bằng `scripts/backup.sh pl_moc`. Đã thử khôi phục bằng `scripts/restore.sh` vào database tạm `pl_moc_truoc_barcode`: chạy được, rồi xóa database tạm.

### Đã làm

| Việc | File | Ghi vào `pl_moc` |
| --- | --- | --- |
| Cấu hình quét: nhập ô → sản phẩm → lô (có lô mới); xuất có hướng dẫn ô → sản phẩm → lô, lô sai báo *Wrong lot*; kiểm kê ô → sản phẩm → lô → số đếm | `scripts/setup_barcode.py` | Có: 1 tùy chọn tạo mới, 15 sửa (lần chạy đầu); chạy lại 0 |
| Dựng lại DB từ seed vẫn có cấu hình | `scripts/rebuild_main_db.py` bước 4 gọi `setup_barcode.py` | Không |
| Kiểm tra qua XML-RPC | `scripts/check_barcode.py` | Không, chạy trên bản nhân bản |
| HTTPS cho iPhone | `docker-compose.yml` (service `caddy`, profile `phone`), `caddy/Caddyfile`, `.env.example`, `config/odoo.example.conf` (`proxy_mode`) | Không |
| Hướng dẫn | `docs/barcode.md`, `docs/seed.md`, `README.md` | |

Dữ liệu mã vạch không phải điền thêm: sản phẩm, quy cách thùng, ô kệ đã có mã trong seed (mục 2), lô quét bằng số lô.

### Phát hiện khi chạy thử (bổ sung cho mục 3b)

Mục 3b chỉ đọc code. Khi chạy thật thì cần sửa thêm ba tùy chọn ngoài các tùy chọn đã nêu:

| Hiện tượng | Nguyên nhân | Sửa |
| --- | --- | --- |
| Xuất: bật `forced` cho lô rồi mà quét đúng lô vẫn báo *Wrong lot* | Nhóm *Picking OUT* lấy việc cần làm theo move (`source_pending_moves = move_ids`), move không có lô nên `guided_lot_id` trống | `source_pending_moves = move_line_ids` |
| Kiểm kê: *Apply* không có quant nào | `display_read_quant` của nhóm *Inventory* tắt, nút Apply chỉ lấy quant chưa đếm | Bật `display_read_quant` |
| Kiểm kê lô vừa nhập tạo quant thứ hai, Apply sai tồn | Nhóm *Picking IN* bật `auto_put_in_pack`: Validate xong đóng hàng vào kiện `PACK...`, kể cả phiếu không qua màn hình quét (`stock_barcodes/models/stock_picking.py:59-64`). Kiểm kê không quét kiện nên tạo quant mới không kiện | Tắt `auto_put_in_pack`. Trên `pl_moc` cũ, mọi phiếu nhập đều bị đóng kiện như vậy; bản backup chạy `check_flow` cho thấy `kiện PACK0000001` |

Thêm `no_increase_qty_done` cho kiểm kê: đếm lại cùng lô thì thay số, không cộng dồn. `action_confirm` của module trả về dict có khóa số, XML-RPC báo `dictionary key must be string` sau khi giao dịch đã commit. `check_barcode.py` bỏ qua lỗi này như `chung.goi` bỏ qua `cannot marshal`. Upstream đang sửa ở PR #787.

Giới hạn còn lại: khi xuất, quét nhầm ô hay nhầm sản phẩm chỉ bị báo lúc quét lô, vì module so lúc ghi dòng. Muốn từ chối ngay lúc quét thì phải sửa code (phương án c).

### Kết quả các check trên `pl_moc` (2026-12-05, sau khi chạy `setup_barcode.py`)

| Script | Kết quả |
| --- | --- |
| `check_barcode.py` | **PASS** cả 4 bước. Nhập `PL/IN/00001`: `A-01-1` → `2990000000101` → `LBARCODE01` → 60, done, lô ở `A-01-1` có hạn dùng. Xuất `PL/OUT/00001`: giữ `L251223`, quét `L260505` báo *Wrong lot*, `LKHONGCO99` bị từ chối, quét `L251223` → done. Kiểm kê: `LBARCODE01` đếm 57 rồi 58, Apply 60 → 58 |
| `check_barcode.py --skip-setup` | FAIL ở bước 1 như mong đợi: ô đích lấy sẵn `PL/Stock`, không bắt quét ô |
| `check_o2c.py` | PASS |
| `check_fefo.py` | PASS |
| `check_route.py` | PASS |
| `check_p2p.py` | PASS |
| `seminar3/check_flow.py` | **FAIL**, đã có từ trước, không do thay đổi này: xem dưới |
| `rebuild_main_db.py --skip-swap --yes` | Chạy hết (42 giây), bước 4 in cấu hình quét đúng; đã xóa `pl_moc_new` |

`check_flow.py` mặc định nhân bản `phanlam_seminar3`, database không được đụng. Nên đã dựng bản seminar tạm từ `pl_moc` bằng `make_seminar_db.py --src pl_moc --db pl_flow_seminar` rồi chạy `check_flow.py --src pl_flow_seminar --db pl_flow_check`. Kết quả FAIL ở bước 4: `reserved 0, mong đợi 30`. Làm y hệt trên bản khôi phục từ backup trước thay đổi cũng FAIL đúng chỗ đó, nên lỗi có sẵn. Có thể do lô seminar `SIM-2610-A` ghi cứng hạn 30/04/2027: đến ngày 05/12/2026 lô còn dưới 30% hạn dùng, `pl_fefo_pick` không giữ cho khách. Nguyên nhân này chưa kiểm. Các database tạm đã xóa; `phanlam_seminar3` và `phanlam_seminar3_clean` không bị đụng.

### HTTPS cho iPhone

Đã kiểm từ máy Mac với `PHONE_HOST=ten-may.local`. Chứng chỉ gốc tải được ở `http://…:8080/root.crt` (`application/x-x509-ca-cert`), và chứng chỉ máy chủ có SAN `DNS:ten-may.local`. Gọi `https://…:8443` bằng IP Wi-Fi `<IP Wi-Fi của máy>`, xác thực bằng chứng chỉ gốc đó: đăng nhập `pl_moc` chuyển về `https://…/odoo` (nhờ `proxy_mode`), giao diện trả 200, websocket nâng cấp được (101). Trang chọn database trả 200. `/web/database/manager`, `/web/database/list`, `/web/database/drop`, `/xmlrpc/2/db` và `/jsonrpc` trả 403.

**Chưa kiểm** (tại thời điểm này): cài chứng chỉ lên iPhone thật và đọc mã bằng camera iPhone. Phần này cần người cầm máy làm theo [barcode.md](barcode.md#quét-bằng-iphone). Sau đó nhóm đã quét được bằng iPhone thật, xem [mục dưới](#trang-quét-trên-điện-thoại-pl_scan_mobile).

## Trang quét trên điện thoại (`pl_scan_mobile`)

Thêm sau giai đoạn 2, theo yêu cầu quét bằng iPhone mà không phải đăng nhập rồi bấm qua từng màn hình của app Barcodes. Mô tả và cách dùng ở [barcode.md](barcode.md#trang-quét-trên-điện-thoại).

- Backup trước khi cài module và tạo tài khoản lên `pl_moc`: `backups/pl_moc_20261205_224219`.
- Ghi vào `pl_moc`: cài `pl_scan_mobile`; `setup_barcode.py` tạo tài khoản `may_quet_kho` (mật khẩu trong `.env` local, biến `MAY_QUET_PASSWORD`). Không sửa tùy chọn quét nào (lần chạy báo `Gán nhóm: 0; tùy chọn tạo mới: 0, sửa: 0`).
- Không sửa `pl_fefo_pick`, `pl_delivery_route`, không đụng `phanlam_seminar3`, `phanlam_seminar3_clean`.

| Kiểm tra | Kết quả |
| --- | --- |
| `check_scan_mobile.py` (mới) | **PASS** 4 bước: đăng nhập máy quét vào thẳng `/scan`, không sửa được đơn bán, đơn mua; nhận hàng thiếu tạo phiếu bổ sung; soạn hàng báo *Sai lô*, quét đúng lô tự hoàn tất; kiểm kê ghi số đếm, tồn chờ Apply |
| `check_barcode`, `check_o2c`, `check_fefo`, `check_route`, `check_p2p` | **PASS** |
| `rebuild_main_db.py --skip-swap --yes` | OK trong 37 giây: cài `pl_scan_mobile`, bước 4 tạo `may_quet_kho`; `pl_moc_new` đã xóa sau đó |
| Mở `/scan` ở cỡ màn hình điện thoại (trình duyệt trên máy, gõ mã thay camera) | Đăng nhập vào thẳng trang quét; soạn hàng nhắc đúng lô, lô không có báo đỏ, lô đúng tự hoàn tất; nhận hàng hiện ô nhập số lượng, gợi ý đủ số còn lại |
| Camera trên iPhone thật | **Quét được** (nhóm thử ngày 2026-12-05 qua `caddy`, trên bản nhân bản `pl_scan_demo` có sẵn 2 phiếu nhận, 2 phiếu xuất) |

Phát hiện khi chạy thử:

- Quyền kho chuẩn của Odoo (`stock.group_stock_user`) cho đọc **và sửa** đơn bán, đơn mua. Module thêm luật theo nhóm *Máy quét kho* chặn tạo, sửa, xóa đơn và dòng đơn; hoàn tất phiếu vẫn cập nhật số đã giao, đã nhận trên đơn.
- Hoàn tất phiếu có phiếu bổ sung thì Odoo ghi tin nhắn vào phiếu, người ghi phải có email: tài khoản máy quét đặt email `may_quet_kho@example.com`, cùng kiểu với `admin@example.com`.
- Quét nhầm lô khi xuất thì `stock_barcodes` xóa ô và sản phẩm đã quét, phải quét lại từ ô. Trang hiện lại câu nhắc từ đầu nên không bị lạc bước.
- `pl_moc` chỉ có tiếng Anh nên đơn vị tính hiện `Units`.
- Đăng nhập từ trang chủ mang theo `redirect=/odoo?db=pl_moc`, nên tài khoản máy quét bị đưa vào giao diện Odoo: sửa để tài khoản này luôn vào `/scan`.
- Bộ đọc mặc định của ZXing (`HybridBinarizer`) không đọc được mã Code128 dài như mã phiếu: trang đọc thêm bằng `GlobalHistogramBinarizer`. Odoo cho trình duyệt giữ file static một tuần, nên trang gắn `?v=<giờ sửa file>` vào JS, CSS.
- Mở thẳng `/scan` khi phiên chưa chọn database thì Odoo báo 404 (trang của module chỉ có khi đã biết database): đăng nhập qua trang có `db`, ví dụ `/web/login?db=pl_moc&redirect=/scan`.
- Backup trước khi cập nhật module lần hai trên `pl_moc`: `backups/pl_moc_20261205_231145`.
