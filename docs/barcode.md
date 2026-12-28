# Quét mã vạch

App **Barcodes** đến từ module OCA `stock_barcodes`. Nhóm có thêm ba module:

- `pl_product_barcode`: nút **Generate Barcode** trên form sản phẩm, sinh mã EAN-13 nội bộ.
- `pl_barcode_camera`: quét bằng camera máy tính, giống luồng "Quét hoặc chạm" của bản Odoo Enterprise.
- `pl_scan_mobile`: trang quét riêng cho điện thoại tại `/scan`, dùng chung một tài khoản máy quét (mục [Trang quét trên điện thoại](#trang-quét-trên-điện-thoại)).

## Cài module

~~~powershell
docker compose run --rm odoo odoo -d <db> -i stock_barcodes,pl_barcode_camera,pl_product_barcode,pl_scan_mobile --stop-after-init
docker compose restart odoo
~~~

Sửa file JS, XML template hoặc SCSS trong `static/` thì phải `docker compose restart odoo`, vì Odoo chỉ build lại bundle asset khi khởi động. Sửa file Python hoặc view XML thì chạy lại lệnh trên với `-u <tên module>` thay cho `-i`.

## Cấu hình trong database

Chạy `scripts/setup_barcode.py` lên database. `rebuild_main_db.py` đã gọi script này ở bước 4, nên database dựng lại từ seed có sẵn cấu hình. Chạy lại không đổi gì thêm.

~~~bash
export ODOO_PASSWORD='<mật khẩu admin Odoo>'
python3 scripts/setup_barcode.py --db pl_moc
~~~

Script gán nhóm tùy chọn cho các loại thao tác của kho:

| Operation Type | Barcode option group |
| --- | --- |
| Receipts | Picking IN options |
| Delivery Orders | Picking OUT options |
| Internal Transfers | Picking Internal options |

Rồi sửa tùy chọn quét, vì bộ mặc định của module không quét được ô kệ khi nhập và kiểm kê, không quét được sản phẩm và lô khi xuất, không tạo lô mới khi nhập và không chặn lô sai ([barcode_check.md](barcode_check.md#3b-với-oca-stock_barcodes-đã-cài-trên-pl_moc)):

| Màn hình | Thứ tự quét | Sau khi quét |
| --- | --- | --- |
| Nhập (*Picking IN options*) | ô kệ đích → sản phẩm → số lô | Số lô chưa có thì nhận làm lô mới. Nhập số lượng, bấm *Confirm*. Lô mới được tạo khi Validate, hạn dùng tính theo sản phẩm |
| Xuất (*Picking OUT options*, có hướng dẫn) | ô kệ nguồn → sản phẩm → lô | Màn hình chỉ dòng đã giữ theo FEFO, số lượng lấy sẵn từ dòng đó. Quét đúng lô thì dòng được ghi luôn; quét lô khác thì báo **Wrong lot**, không ghi gì |
| Kiểm kê (*Inventory options*) | ô kệ → sản phẩm → lô | Nhập số đếm, bấm *Confirm*. Đếm lại cùng lô thì số mới thay số cũ. Ô giữ nguyên để đếm tiếp. *Apply* ghi chênh lệch vào tồn |

Mã của ô kệ là cột *Barcode* của vị trí (`A-01-1`...), mã sản phẩm là EAN-13 trong seed, mã lô là số lô. Một số lô dùng chung cho nhiều sản phẩm, nên luôn quét sản phẩm trước lô.

Hai thay đổi phụ:

- Nhập: tắt *Auto put in pack*. Bật thì mọi phiếu nhập Validate xong (kể cả không qua màn hình quét, vì module sửa `button_validate`) đều bị đóng vào một kiện `PACK...`. Tồn của nhóm không dùng kiện, và kiểm kê không quét kiện sẽ tạo quant thứ hai cho cùng lô.
- Xuất: việc cần làm lấy theo dòng chi tiết (*Pending moves source* = move lines) để có lô đã giữ mà so. Lấy theo move thì không có lô nên quét lô nào cũng báo sai.

Ô kệ hay sản phẩm sai khi xuất chỉ bị báo (*Wrong location*, *Wrong product*) khi quét đến lô, vì module so sánh lúc ghi dòng. Quét nhầm ô thì bấm nút xóa giá trị trên màn hình rồi quét lại.

## Mã vạch cho sản phẩm

Hàng mua về đã có mã EAN in sẵn trên bao bì thì gõ hoặc quét mã đó vào ô **Barcode** của sản phẩm.

Hàng chưa có mã thì bấm **Generate Barcode** trên form sản phẩm (nút ở hàng trên, cạnh *Print Labels*). Module `pl_product_barcode` ghép `200` với 9 chữ số lấy từ sequence `pl_product_barcode.ean13`, rồi thêm chữ số kiểm tra. Sản phẩm đầu tiên nhận `2000000000015`, sản phẩm sau nhận `2000000000022`, cứ thế tăng dần. GS1 dành tiền tố `200`–`299` cho mã nội bộ, nên mã sinh ra không trùng mã EAN thật của nhà sản xuất. Với bộ quy tắc *Default Nomenclature*, tiền tố này không đụng các quy tắc mã cân (`21`), vị trí (`414`), lot (`10`) hay package (`PACK`).

Nút chỉ hiện khi sản phẩm chưa có mã, thuộc loại *Goods* và không có nhiều biến thể. Sản phẩm nhiều biến thể thì sinh mã trên form của từng biến thể. Odoo Community không có sẵn nút này. Module OCA `barcodes_generator_product` làm được việc tương tự nhưng cần thư viện `python-barcode`, mà official image không có.

Sinh mã xong, bấm **Print Labels**, chọn khổ tem rồi **Confirm** để lấy file PDF in tem.

## Quét bằng camera

Có hai chỗ mở camera:

- Menu chính của app Barcodes: bấm hình mã vạch "Scan or tap". Ở màn hình này `stock_barcodes` chỉ nhận mã của *Barcode Actions* (in tại **Inventory > Configuration > Barcodes > Barcode Actions > Print barcodes**). Quét mã sản phẩm ở đây sẽ báo "No action found".
- Màn hình quét của phiếu: nút 📷 trên thanh tím. Mở phiếu bằng nút **Scan barcodes** trên form phiếu, hoặc qua *Barcodes > Picking IN > Receipts*.

Hộp thoại có video camera và ô *Enter a barcode...*. Camera đọc được mã thì hộp thoại tự đóng. Không đọc được thì gõ mã vào ô rồi bấm *Apply*. Mã đi vào Odoo giống hệt mã từ máy quét USB, nên âm báo, số lượng và kiểm tra sản phẩm vẫn do `stock_barcodes` xử lý.

Mã EAN-13 cần khoảng trắng hai bên vạch mới đọc được. Tem từ *Print Labels* đã có sẵn lề trắng. Còn ảnh lấy từ link `/report/barcode/EAN13/<mã>` thì cắt sát vạch, nên khi đưa lên màn hình điện thoại phải để nền trắng xung quanh, đừng để nền đen của trình xem ảnh.

Trình duyệt chỉ cho dùng camera trên `localhost` hoặc HTTPS, nên trên máy tính mở Odoo bằng http://localhost:8069; trên điện thoại xem mục dưới. Lần đầu trình duyệt sẽ hỏi quyền camera; lỡ chặn thì bật lại ở biểu tượng bên trái thanh địa chỉ. Camera MacBook lấy nét cố định, nên tem nhỏ khó đọc: in tem to và giữ cách camera khoảng 15–25 cm.

Không dùng camera thì có thể quét bằng app điện thoại gửi mã sang máy tính như bàn phím. App phải gửi kèm Enter sau mỗi mã và gõ cả chuỗi một lần, vì Odoo chỉ coi là mã quét khi các phím cách nhau dưới 150 ms (tham số hệ thống `barcode.max_time_between_keys_in_ms`).

## Quét bằng iPhone

Điện thoại mở Odoo bằng Safari rồi dùng nút 📷 như trên. Hai điều phải có: điện thoại vào được Odoo qua mạng Wi-Fi, và Odoo phải chạy HTTPS, vì Safari chặn camera trên `http://<IP>`. Service `caddy` trong `docker-compose.yml` lo cả hai: nhận HTTPS ở cổng 8443 của máy tính rồi chuyển vào Odoo. Service này nằm trong profile `phone`, `docker compose up` thường không chạy nó và Odoo vẫn chỉ mở trên `127.0.0.1`.

### Làm một lần

1. Lấy tên Bonjour của máy tính: macOS chạy `scutil --get LocalHostName` (ví dụ `ten-may`), tên dùng là `ten-may.local` viết thường. Ghi vào `.env`: `PHONE_HOST=ten-may.local`. Tên `.local` không đổi khi đổi mạng Wi-Fi, nên chứng chỉ không phải cấp lại.
2. Trong `config/odoo.conf` thêm `proxy_mode = True` (có trong `config/odoo.example.conf`), rồi `docker compose restart odoo`.
3. Bật: `docker compose --profile phone up -d caddy`. Caddy tự tạo CA nội bộ và chứng chỉ cho `PHONE_HOST`, lưu trong volume `caddy_data`.
4. Điện thoại và máy tính cùng một mạng Wi-Fi. Trên iPhone, mở Safari vào `http://ten-may.local:8080/root.crt`, chọn *Cho phép* tải hồ sơ cấu hình.
5. *Cài đặt > Đã tải về hồ sơ* (hoặc *Cài đặt chung > VPN & Quản lý thiết bị*) > *Caddy Local Authority* > *Cài đặt*.
6. *Cài đặt > Cài đặt chung > Giới thiệu > Cài đặt tin cậy chứng nhận* > bật *Caddy Local Authority*. Thiếu bước này thì Safari vẫn báo kết nối không an toàn.

### Mỗi lần demo

~~~bash
docker compose --profile phone up -d caddy
~~~

Trên iPhone mở `https://ten-may.local:8443/scan` (trang quét riêng, mục dưới), hoặc `https://ten-may.local:8443` để dùng app *Barcodes* của Odoo rồi bấm 📷. Lần đầu Safari hỏi quyền camera. Xong thì tắt:

~~~bash
docker compose --profile phone stop caddy
~~~

`caddy` đặt `restart: "no"`, nên khởi động lại Docker cũng không tự mở Odoo ra mạng.

### Lưu ý

- Bật `caddy` thì máy nào cùng Wi-Fi cũng mở được trang đăng nhập Odoo. Caddy chặn quản lý database (`/web/database/*`, trừ trang chọn database) và XML-RPC, JSON-RPC (`/xmlrpc`, `/jsonrpc`) từ cổng này, nhưng đăng nhập thì vẫn được: đặt mật khẩu `admin` mạnh cho database dùng demo, đổi mật khẩu các database thử còn để `admin`, và tắt `caddy` khi không dùng.
- Wi-Fi ở trường thường chặn các máy nói chuyện với nhau. Khi đó bật *Điểm truy cập cá nhân* trên iPhone rồi cho máy tính bắt mạng đó.
- Cổng đổi được bằng `PHONE_HTTPS_PORT`, `PHONE_CERT_PORT` trong `.env`.
- Các script `scripts/*.py` vẫn gọi `http://localhost:8069`, không đi qua Caddy.

## Trang quét trên điện thoại

Module `pl_scan_mobile` thêm trang `/scan` cho máy quét dùng chung của kho: một iPhone, một tài khoản, ai cầm máy cũng quét được. Trang không tải giao diện Odoo; camera bật sẵn và đọc mã liên tục (thư viện ZXing có sẵn trong Odoo), quét đúng thì nháy xanh, kêu bíp, quét sai thì nháy đỏ, kêu trầm và báo lý do bằng tiếng Việt.

Bố cục: nửa trên là camera tràn viền với khung quét mã vạch (chữ nhật ngang, góc mảnh, vạch ngắm đỏ, vùng ngoài phủ tối nhẹ), nút quay lại, *Thoát*, *Gõ mã* và ô thông tin phiếu nổi trên hình. Nửa dưới là tấm nền sáng cuộn riêng: câu nhắc bước tiếp theo, mã cần quét, thanh bước (ô → sản phẩm → lô → số lượng) và danh sách hàng chia dòng như bảng.

Phía server gọi đúng các màn hình quét của `stock_barcodes` như app *Barcodes*, nên thứ tự quét và kiểm tra ô, sản phẩm, lô là cấu hình của `setup_barcode.py` (mục trên), lô còn đủ hạn là của `pl_fefo_pick`. Module thêm hai việc: phiếu xuất soạn xong chỉ ghi *đã soạn*, và nhận lô mới phải nhập hạn dùng.

| Mục | Làm gì |
| --- | --- |
| Màn hình đầu | 3 ô: **Nhận hàng**, **Soạn hàng xuất** (kèm số phiếu đang chờ), **Kiểm kê**. Quét mã in trên phiếu giấy (ví dụ `PL/OUT/00012`) là vào thẳng phiếu |
| Nhận hàng | Quét ô kệ cất → sản phẩm → số lô → hạn dùng in trên bao bì (chỉ lô mới) và số lượng (có nút cộng 1 thùng). Nhận đủ thì phiếu tự hoàn tất. Thiếu thì bấm *Hoàn tất phiếu*, chọn tạo phiếu bổ sung cho phần còn thiếu hoặc bỏ |
| Soạn hàng xuất | Trang nhắc ô, sản phẩm, lô FEFO đang giữ ("Cần: L251223"). Quét ô → sản phẩm → lô; lô khác báo *Sai lô*, không ghi gì. Lấy đủ mọi dòng thì phiếu được ghi **đã soạn**, chờ giao. Thiếu thì bấm *Kết thúc soạn* > *Kết thúc, ghi soạn thiếu* |
| Kiểm kê | Quét ô → sản phẩm (hoặc thùng) → lô → nhập số đếm. Ô giữ nguyên để đếm tiếp. Trang chỉ ghi số đếm; quản lý kho áp chênh lệch trên Odoo (*Inventory > Physical Inventory*, *Apply*) |

**Soạn hàng xuất.** Soạn không phải *Validate*: tồn kho và số đã giao trên đơn chưa đổi. Phiếu vẫn *Ready*, vẫn nằm trong chuyến và Batch Transfer.

| Trạng thái trên phiếu (*Picking Status*) | Khi nào | Trên `/scan` | Trên Odoo |
| --- | --- | --- | --- |
| *Picking in Progress* | Đã quét được dòng đầu, chưa kết thúc | Còn trong danh sách, nhãn *Đang soạn* | Chưa *Validate* được. Kết thúc bằng `/scan` hoặc nút *Finish Picking* |
| *Picked Short* | Kết thúc khi còn thiếu | Còn trong danh sách, nhãn *Soạn thiếu*; mở lại để lấy tiếp | *Quantity* là số đã lấy, nhỏ hơn *Demand* |
| *Picked* | Lấy đủ | Không còn trong danh sách | *Quantity* bằng *Demand* |

- Khi xe về, điều phối mở phiếu trên Odoo, sửa *Quantity* bằng số khách thực nhận, *Validate*, chọn *Create Backorder* hoặc *No Backorder*. Lúc này mới trừ tồn và ghi đã giao. Dòng có nhiều lô thì sửa ở chi tiết dòng để chọn đúng lô khách trả lại; sửa thẳng *Quantity* thì Odoo bớt lô được giữ sau cùng.
- Phiếu đã soạn không tự giữ thêm hàng mới về. Đơn bán tăng số lượng sau khi soạn thì phiếu chuyển lại thành *Picked Short*.
- Nút *Pick Again* bỏ số đã lấy, đưa phiếu về danh sách chờ soạn.
- Khách chỉ thấy "Đang giao" trên portal khi phiếu đã có chuyến và đã soạn (*Picked* hoặc *Picked Short*). Không soạn qua `/scan` thì khách thấy "Đang soạn hàng" cho tới khi *Validate*.
- Hai máy mở cùng một phiếu: mở phiếu đang soạn dở thì trang nhắc có thể máy khác đang soạn. Máy kia soạn xong trước thì máy này báo "đã được soạn xong trên máy khác", không báo xong khống. Bấm cùng lúc thì thao tác chạy lần lượt, không ghi trùng.
- Chỉ điều phối và quản lý kho *Validate* được phiếu giao khách ([phan_quyen.md](phan_quyen.md#nút-cần-nhóm-riêng)).

**Ô gợi ý.** Trước bước quét ô, trang hiện *Ô gợi ý* theo quy tắc cất hàng (putaway), đúng ô Odoo ghi trên phiếu. Phiếu nhiều mặt hàng thì mỗi dòng hàng cũng ghi ô gợi ý của nó. Quét ô khác vẫn làm tiếp được, nhưng trang báo "Ô ... khác ô gợi ý ..." cho tới khi ghi xong lô đó.

**Nhận hàng.** Lô mới phải nhập hạn dùng in trên bao bì, thiếu thì không ghi.

| Trường hợp | Trang làm gì |
| --- | --- |
| Còn từ 70% hạn dùng | Ghi bình thường |
| Dưới 70% | Cảnh báo đỏ kèm % còn lại. Phải bấm *Vẫn nhận lô này*; phiếu nhập ghi lại ai đã nhận |
| Dài hơn hạn dùng của sản phẩm | Hỏi lại, thường là gõ nhầm năm |
| Đã hết hạn | Không nhận |
| Lô đã có trong hệ thống | Hiện hạn đang lưu, không cho ghi đè. Bao bì ghi khác thì báo quản lý kho sửa trên Odoo |

% còn lại = số ngày còn lại / *Expiration Time* của sản phẩm. Mức 70% là hằng số `MUC_NHAN_PCT` trong `custom_addons/pl_scan_mobile/services/han_dung.py`. Quy tắc này chỉ có ở `/scan`; nhận trên form phiếu của Odoo thì tự nhập *Expiration Date*, không có cảnh báo.

**Kiểm kê.** Trang chỉ ghi số đếm. *Apply* chỉ quản lý kho làm được; người khác không thấy nút, gọi qua API cũng bị từ chối.

Camera không đọc được thì bấm *Gõ mã* ở góc dưới trái camera, thanh nhập mở ở đáy. Chạm *Thoát* để đăng xuất.

### Tài khoản máy quét

`setup_barcode.py` tạo tài khoản `may_quet_kho` (tên *Máy quét kho*) khi đã cài `pl_scan_mobile`, và `rebuild_main_db.py` chạy script này ở bước 4 nên dựng lại database vẫn còn. Mật khẩu lấy từ biến môi trường `MAY_QUET_PASSWORD`, không ghi trong repo; không đặt biến thì tài khoản tạo ra chưa đăng nhập được. Chạy lại với mật khẩu khác thì script đặt lại mật khẩu.

~~~bash
export MAY_QUET_PASSWORD='<mật khẩu máy quét>'
python3 scripts/setup_barcode.py --db pl_moc
~~~

- Tài khoản chỉ có nhóm **Máy quét kho** (kéo theo quyền kho mức người dùng). Đăng nhập xong vào thẳng `/scan`.
- Quyền kho chuẩn của Odoo cho người kho đọc và sửa đơn bán, đơn mua. Nhóm *Máy quét kho* có luật chặn tạo, sửa, xóa đơn bán, đơn mua và dòng đơn; vẫn đọc được (phiếu kho trỏ tới đơn). Không vào được kế toán.
- Phiên đăng nhập của Odoo hết hạn sau 7 ngày không dùng, khi đó đăng nhập lại.

### Cài lên iPhone

Cần HTTPS như mục [Quét bằng iPhone](#quét-bằng-iphone) (bật `caddy`, cài chứng chỉ một lần). Rồi:

1. Safari mở `https://ten-may.local:8443`, chọn database, đăng nhập `may_quet_kho`: Odoo chuyển thẳng tới `/scan`. Mở thẳng `/scan` khi chưa chọn database thì Odoo báo 404.
2. Nút chia sẻ > *Thêm vào MH chính*. Biểu tượng *Quét kho* mở trang toàn màn hình như một app.
3. Mở từ biểu tượng, đăng nhập một lần nữa (app trên màn hình chính giữ phiên riêng với Safari), cho phép camera.

## Kiểm thử

`scripts/check_barcode.py` nhân bản `pl_moc` thành `pl_barcode_check`, chạy `setup_barcode.py` lên bản đó (chạy hai lần, lần hai phải không đổi gì), rồi quét qua XML-RPC đúng hàm màn hình quét gọi: ghi mã vào ô *barcode* rồi gọi `dummy_on_barcode_scanned`, như test của module OCA. Xong thì xóa bản nhân bản.

~~~bash
python3 scripts/check_barcode.py
python3 scripts/check_barcode.py --keep         # giữ pl_barcode_check để xem trên giao diện
python3 scripts/check_barcode.py --skip-setup   # thử âm: giữ tùy chọn mặc định, phải FAIL ở bước 1
~~~

| Bước | Làm gì | Kiểm tra |
| --- | --- | --- |
| 0 | `setup_barcode.py` hai lần; đếm mã vạch có sẵn | Lần hai không sửa gì; sản phẩm, ô kệ, loại thao tác đều có mã |
| 1. Nhập | Đơn mua 1 thùng. Quét sản phẩm trước ô (phải bị từ chối), rồi ô → sản phẩm → lô mới `LBARCODE01` → số lượng → Confirm → Validate | Phiếu done, lô mới nằm đúng ô vừa quét, có hạn dùng |
| 2. Xuất FEFO | Đơn bán 1 thùng cùng mã, Odoo giữ lô hạn gần nhất. Quét sản phẩm trước ô (từ chối), ô → sản phẩm → lô khác cùng ô (*Wrong lot*), lô không có (từ chối), rồi lô đang giữ → Validate | Quét nhầm không ghi gì; phiếu done; tồn lô giữ giảm 1 thùng, lô sai không đổi |
| 3. Kiểm kê | Màn hình *Inventory*. Quét sản phẩm trước ô (từ chối), ô → sản phẩm → lô → số đếm thiếu 3, Confirm; quét lại, đếm thiếu 2, Confirm → Apply | Số đếm sau thay số trước; tồn lô bằng số đếm |

Kết quả ngày 2026-12-05 xem [barcode_check.md](barcode_check.md#giai-đoạn-2-kết-quả).

`scripts/check_scan_mobile.py` chạy thử trang `/scan` trên bản nhân bản `pl_scan_check`, đăng nhập bằng `may_quet_kho` (mật khẩu tự sinh trên bản nhân bản) và gọi đúng API mà trang gọi:

~~~bash
python3 scripts/check_scan_mobile.py
python3 scripts/check_scan_mobile.py --keep   # giữ pl_scan_check để mở /scan xem
~~~

| Bước | Làm gì | Kiểm tra |
| --- | --- | --- |
| 0 | `setup_barcode.py` hai lần; đăng nhập form `/web/login` bằng `may_quet_kho` | Vào thẳng `/scan`; tài khoản không sửa được đơn bán, đơn mua, không vào kế toán |
| 1. Nhận hàng | Đơn mua 2 thùng. Quét mã phiếu mở phiếu; sản phẩm trước ô bị từ chối; ô → sản phẩm → lô mới → 1 thùng; Hoàn tất, chọn tạo phiếu bổ sung | Phiếu done, lô mới 1 thùng ở ô vừa quét, phiếu bổ sung còn 1 thùng |
| 2. Soạn hàng | Đơn bán 1 thùng. Trang nhắc ô và lô FEFO; sản phẩm trước ô bị từ chối; lô khác cùng ô báo *Sai lô* và nhắc quét lại số lô; lô không có bị từ chối; lô đúng | Quét nhầm không ghi gì; quét đúng thì phiếu *đã soạn*, vẫn *Ready*, tồn hai lô không đổi, số đã giao 0 |
| 3. Kiểm kê | Ô → sản phẩm → lô → số đếm thiếu 2 | Số đếm ghi vào quant, tồn chưa đổi (chờ Apply) |

Từ ngày 2026-12-25 bước 1 có thêm nhập hạn dùng, và bước 2 đổi kỳ vọng: trước đây quét đủ thì phiếu xuất Done và trừ tồn, nay chỉ ghi đã soạn. Chạy lại ngày 2026-12-25: PASS cả 4 bước.

`scripts/check_warehouse_flow.py` kiểm phần còn lại của luồng kho bằng đúng tài khoản từng vai trò, trên bản nhân bản `pl_warehouse_check`: soạn đủ và soạn thiếu, giao thiếu có và không backorder, hai lô khác hạn, quyền *Validate* và *Apply* qua từng đường gọi API. Kết quả: [report/00_doi_chieu.md](report/00_doi_chieu.md#kết-quả-kiểm-tra-sau-khi-sửa).

Kết quả cũ, ngày 2026-12-05 trên bản nhân bản của `pl_moc`: PASS cả 4 bước. Mở thử `/scan` trên trình duyệt ở cỡ màn hình điện thoại (gõ mã thay cho camera): đăng nhập vào thẳng trang quét, soạn hàng nhắc đúng lô, quét lô không có báo đỏ, quét đúng lô thì phiếu tự hoàn tất. Cùng ngày, quét bằng camera iPhone thật trên bản nhân bản `pl_scan_demo` (qua `caddy`): quét được.

Lần kiểm trước, ngày 2026-10-16 trên `erp_smoke` (macOS, Odoo 18.0-20260926): cài `pl_barcode_camera` không lỗi. Hộp thoại mở được từ menu chính và từ màn hình quét của `WH/IN/00001`. Nhập mã sản phẩm qua ô *Enter a barcode...* làm số lượng của phiếu tăng từ 0/5 lên 1/5. Ở menu chính, một mã không gắn action nào báo "No action found". Phần đọc mã từ video chưa kiểm được trong lần này, vì trình duyệt dùng để test chặn camera.

Cùng ngày, `pl_product_barcode` sinh mã `2000000000015` cho sản phẩm mới tạo trên giao diện; Odoo xác nhận đây là EAN-13 hợp lệ. *Print Labels* khổ `2 x 7 with price` in ra tem có đúng mã đó. Thư viện ZXing (thư viện hộp thoại camera dùng) đọc được ảnh mã này khi có lề trắng, và không đọc được khi ảnh cắt sát vạch.
