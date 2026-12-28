# Phân quyền và bảo mật

Tài khoản nghiệp vụ do các script `setup_*` tạo, chạy lại không đổi gì nếu đã đúng và ghi đè nhóm cho khớp (thừa nhóm thì bỏ). `rebuild_main_db.py` gọi các script này ở bước 4 và kiểm nhóm của từng tài khoản ở bước 5. Mật khẩu lấy từ biến môi trường trong `.env` (xem `.env.example`), không in ra, không commit; thiếu biến thì tài khoản được tạo nhưng chưa đăng nhập được.

## Vai trò

| Vai trò | Tài khoản | Script, biến mật khẩu | Nhóm Odoo | Việc chính |
| --- | --- | --- | --- | --- |
| Giám đốc | `giam_doc` | `setup_purchase.py`, `GIAM_DOC_PASSWORD` | Purchase / Administrator, Sales / Administrator, Inventory / Administrator, đọc Invoicing (`account.group_account_readonly`) | Duyệt đơn mua; xem bán hàng, kho, hóa đơn và các dashboard |
| NV mua hàng | `nv_mua_hang` | `setup_purchase.py`, `NV_MUA_HANG_PASSWORD` | Purchase / User, Inventory / User | Lập đơn mua từ Replenishment, nhận hàng |
| Quản lý bán hàng | `ql_ban_hang` | `setup_sales.py`, `QL_BAN_HANG_PASSWORD` | Sales / Administrator | Duyệt hoặc từ chối đơn giữ vì công nợ |
| NV kinh doanh | `nv_kinh_doanh` | `setup_sales.py`, `NV_KINH_DOANH_PASSWORD` | Sales / User: Own Documents Only | Báo giá, xác nhận đơn của mình |
| Kế toán | `ke_toan` | `setup_roles.py`, `KE_TOAN_PASSWORD` | Invoicing / Administrator, Accounting (`account.group_account_user`), Sales / User: All Documents, Purchase / User | Hóa đơn bán và NCC, thanh toán, báo cáo công nợ |
| Thủ kho | `thu_kho` | `setup_roles.py`, `THU_KHO_PASSWORD` | Inventory / User | Nhận hàng, soạn hàng, ghi số đếm kiểm kê |
| Điều phối giao hàng | `dieu_phoi` | `setup_roles.py`, `DIEU_PHOI_PASSWORD` | Điều phối giao hàng (`pl_delivery_route`, kéo theo Inventory / User) | Lập kế hoạch giao hàng, lập tuyến, xác nhận; ghi số khách thực nhận và *Validate* phiếu giao khách |
| Quản lý kho | `quan_ly_kho` | `setup_roles.py`, `QUAN_LY_KHO_PASSWORD` | Inventory / Administrator | Duyệt (*Apply*) chênh lệch kiểm kê, cấu hình kho, báo cáo kho |
| Máy quét kho | `may_quet_kho` | `setup_barcode.py`, `MAY_QUET_PASSWORD` | Máy quét kho (`pl_scan_mobile`, kéo theo Inventory / User) | Trang quét `/scan` trên điện thoại |
| Portal (kỹ thuật) | `portal_api` | `setup_portal.py`, mật khẩu ngẫu nhiên trong `portal/backend/.env` | Sales / User: All Documents, Inventory / User, Invoicing / Billing | Backend portal khách đọc đơn, phiếu, hóa đơn |
| Quản trị | `admin` | `ODOO_PASSWORD` | Settings và mọi nhóm Administrator | Cấu hình, chạy script |

Kế toán có Accounting (`account.group_account_user`) vì menu báo cáo OCA (*Invoicing > Reporting > OCA accounting reports*) yêu cầu nhóm này; Invoicing / Administrator một mình không thấy menu. Kế toán xem được mọi đơn bán và đơn mua để lập hóa đơn từ đơn, nhưng đơn mua do kế toán xác nhận vẫn dừng ở *To Approve* chờ Giám đốc, đơn bán vẫn qua kiểm tra công nợ.

Giám đốc có Sales / Administrator và Inventory / Administrator vì Odoo chỉ mở dashboard *Sales*, *Product* cho nhóm thứ nhất và *Warehouse Metrics* cho nhóm thứ hai. Hai nhóm này kèm quyền làm, không chỉ xem: Giám đốc cũng duyệt được công nợ (và nhận việc To-Do khi có đơn bị giữ), lập kế hoạch giao, *Validate* phiếu giao khách, *Apply* kiểm kê. Thanh toán thì chỉ đọc.

NV kinh doanh chỉ thấy đơn của mình, nên khách phải có *Salesperson*. `setup_sales.py` gán `nv_kinh_doanh` cho khách chưa có ai phụ trách và chuyển đơn của `admin` hoặc chưa có ai sang *Salesperson* của khách; khách, đơn đã có người khác thì giữ nguyên. Khách thêm sau thì đặt *Salesperson* ở tab *Sales & Purchase*, hoặc chạy lại script.

## Kế hoạch giao hàng

Module `pl_delivery_route` (từ bản 18.0.1.1.0) có nhóm **Điều phối giao hàng** (`pl_delivery_route.group_delivery_dispatcher`). Chỉ nhóm này và Inventory / Administrator được tạo, sửa, xóa kế hoạch giao hàng, chuyến, điểm giao và danh sách chưa xếp, và bấm *Compute Routes*, *Confirm*, *Reset to Draft* (các nút ẩn với người khác; gọi qua XML-RPC thì báo lỗi quyền trước khi ghi gì). Inventory / User (thủ kho, NV mua hàng) và máy quét chỉ đọc. Xe giao hàng: Inventory / Administrator sửa, các nhóm kho khác chỉ đọc.

Hoàn tất phiếu kho không cần quyền ghi kế hoạch: xác nhận kế hoạch ghi chuyến vào phiếu xuất và tạo *Batch Transfer*; soạn hàng và *Validate* sau đó chỉ ghi phiếu kho. `portal_api` chỉ đọc chuyến và xe để hiện "Đang giao, xe X, điểm Y/Z", nên không đổi. Cả hai đã chạy thử, xem [Kiểm tra](#kiểm-tra).

## Ma trận vai trò x chức năng

Sinh bằng `python3 scripts/quyen_vai_tro.py --db <database>` (chỉ đọc): với mỗi tài khoản, gộp quyền model (`ir.model.access`) của mọi nhóm tài khoản đang có, kể cả nhóm kéo theo. X tạo, S sửa, Đ đọc, Xóa xóa; `-` không vào được.

Bảng dưới sinh ngày 18/12/2026, thêm cột `quan_ly_kho` ngày 25/12/2026, trên bản nhân bản của `pl_moc` đã cập nhật module và chạy các script `setup_*`; chạy lại trên `pl_moc_new` vừa dựng ra đúng các cột như vậy, trừ `portal_api` (chỉ có sau `setup_portal.py`). Cột `giam_doc` sinh lại ngày 28/12/2026, sau khi thêm quyền xem bán hàng, kho, hóa đơn.

| Chức năng | Model | `giam_doc` | `nv_mua_hang` | `ql_ban_hang` | `nv_kinh_doanh` | `ke_toan` | `thu_kho` | `dieu_phoi` | `may_quet_kho` | `portal_api` | `quan_ly_kho` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Đơn mua | `purchase.order` | X S Đ Xóa | X S Đ Xóa | - | - | X S Đ Xóa | Đ | Đ | Đ | S Đ | Đ |
| Quy tắc tồn Min/Max | `stock.warehouse.orderpoint` | X S Đ Xóa | X S Đ | Đ | Đ | X S Đ | Đ | Đ | Đ | Đ | X S Đ Xóa |
| Đơn bán | `sale.order` | X S Đ Xóa | S Đ | X S Đ Xóa | X S Đ | X S Đ | S Đ | S Đ | S Đ | X S Đ | S Đ |
| Hóa đơn, bút toán | `account.move` | X S Đ Xóa | X S Đ Xóa | Đ | Đ | X S Đ Xóa | - | - | - | X S Đ Xóa | - |
| Thanh toán | `account.payment` | Đ | - | - | - | X S Đ Xóa | - | - | - | X S Đ Xóa | - |
| Phiếu kho | `stock.picking` | X S Đ Xóa | X S Đ Xóa | X S Đ Xóa | X S Đ | X S Đ Xóa | X S Đ Xóa | X S Đ Xóa | X S Đ Xóa | X S Đ Xóa | X S Đ Xóa |
| Lô phiếu (Batch Transfer) | `stock.picking.batch` | X S Đ Xóa | X S Đ Xóa | - | - | - | X S Đ Xóa | X S Đ Xóa | X S Đ Xóa | X S Đ Xóa | X S Đ Xóa |
| Lô hàng, hạn dùng | `stock.lot` | X S Đ Xóa | X S Đ Xóa | - | - | - | X S Đ Xóa | X S Đ Xóa | X S Đ Xóa | X S Đ Xóa | X S Đ Xóa |
| Tồn kho (quant) | `stock.quant` | X S Đ | X S Đ | Đ | Đ | Đ | X S Đ | X S Đ | X S Đ | X S Đ | X S Đ |
| Kế hoạch giao hàng | `pl.delivery.plan` | X S Đ Xóa | Đ | - | - | - | Đ | X S Đ Xóa | Đ | Đ | X S Đ Xóa |
| Chuyến, điểm giao | `pl.delivery.trip` | X S Đ Xóa | Đ | - | - | - | Đ | X S Đ Xóa | Đ | Đ | X S Đ Xóa |
| Xe giao hàng | `pl.vehicle` | X S Đ Xóa | Đ | - | - | - | Đ | Đ | Đ | Đ | X S Đ Xóa |
| Sản phẩm | `product.template` | X S Đ Xóa | Đ | X S Đ Xóa | Đ | X S Đ Xóa | Đ | Đ | Đ | Đ | X S Đ Xóa |
| Khách hàng, NCC | `res.partner` | X S Đ | Đ | X S Đ | Đ | Đ | Đ | Đ | Đ | Đ | X S Đ |
| Nhật ký thay đổi | `auditlog.log` | - | - | - | - | - | - | - | - | - | - |

Bảng chỉ là quyền model. Hai lớp nữa quyết định việc thật sự làm được:

- **Luật bản ghi** (`ir.rule`): NV kinh doanh chỉ thấy và sửa đơn bán của mình; máy quét chỉ đọc đơn bán, đơn mua (`pl_scan_mobile`) dù Inventory / User có quyền sửa; đơn mua, đơn bán, hóa đơn chỉ trong công ty của người dùng.
- **Nút cần nhóm riêng**, kể cả khi có quyền sửa model, xem bảng dưới.

### Nút cần nhóm riêng

| Thao tác | Ai làm được | Người khác bấm thì |
| --- | --- | --- |
| Duyệt đơn mua (*Approve Order*) | Purchase / Administrator (`giam_doc`, admin) | Đơn đứng ở *To Approve* |
| Sửa tăng đơn mua đã duyệt (số lượng, giá, thêm dòng) | Purchase / Administrator (`giam_doc`, admin) | Báo lỗi, đơn giữ nguyên |
| Duyệt, từ chối đơn giữ vì công nợ | Sales / Administrator (`ql_ban_hang`, `giam_doc`, admin) | Lỗi quyền |
| Xác nhận đơn bán vượt hạn mức, có nợ quá hạn | Sales / Administrator xác nhận thẳng, có ghi chú | Đơn bị giữ chờ duyệt |
| Lập tuyến, xác nhận kế hoạch giao hàng | Điều phối giao hàng, Inventory / Administrator | Lỗi quyền |
| *Validate* phiếu giao khách, từng phiếu hay cả Batch Transfer | Điều phối giao hàng, Inventory / Administrator | Lỗi quyền, kể cả gọi qua API |
| Báo giao không thành công (*Delivery Failed*) | Điều phối giao hàng, Inventory / Administrator | Nút ẩn, gọi qua API thì lỗi quyền |
| *Apply* chênh lệch kiểm kê | Inventory / Administrator | Nút ẩn, gọi qua API thì lỗi quyền. Số đếm vẫn giữ |
| Hoàn tất phiếu nhập, chuyển nội bộ, trả nhà cung cấp | Nhóm kho (Inventory / User trở lên) | Kế toán bị lỗi quyền dù bảng trên cho sửa `stock.picking` (qua Purchase / User): validate còn ghi lô, tồn, dòng chi tiết |
| Xem nhật ký thay đổi | Auditlog User (admin) | Lỗi quyền |

Hai dòng về *Validate* và *Apply* chặn ở server, trong `custom_addons/pl_delivery_route/models/stock_move.py` và `custom_addons/pl_scan_mobile/models/`. Phiếu giao khách xét theo điểm đến là khách, nên đổi loại phiếu không vòng qua được. Phiếu tạo thẳng tới địa điểm kiểm kê cũng bị chặn; hủy hàng (*Scrap*) vẫn theo quyền kho chuẩn.

## Kiểm tra

`scripts/check_roles.py` nhân bản database (mặc định `pl_moc`, đổi bằng `--src`), đặt mật khẩu ngẫu nhiên tạm cho `ke_toan`, `thu_kho`, `dieu_phoi`, `may_quet_kho` trên bản nhân bản, rồi đăng nhập bằng từng tài khoản qua XML-RPC: việc của mình phải làm được, việc ngoài quyền phải bị chặn. Xong thì xóa bản nhân bản.

~~~bash
python3 scripts/check_roles.py --src pl_moc_new
~~~

| Vai trò | Làm được | Bị chặn |
| --- | --- | --- |
| `dieu_phoi` | Lập kế hoạch ngày mốc, lập tuyến, xác nhận (4 chuyến, 4 Batch Transfer); tạo, sửa, xóa kế hoạch nháp; *Validate* một phiếu giao khách và cả lô phiếu của một chuyến | Tạo hóa đơn, tạo đơn mua |
| `thu_kho` | Đọc kế hoạch, chuyến, điểm giao | *Validate* phiếu giao khách và cả lô phiếu; tạo, sửa, lập tuyến kế hoạch; xóa chuyến; tạo hóa đơn; xem nhật ký |
| `may_quet_kho` | Đọc kế hoạch | Tạo kế hoạch |
| `ke_toan` | Lập và post hóa đơn từ đơn đã giao; ghi nhận thanh toán; mở báo cáo tuổi nợ | Hoàn tất phiếu kho; tạo kế hoạch giao hàng; duyệt đơn mua; duyệt công nợ |

`scripts/check_warehouse_flow.py` kiểm kỹ hai quyền mới: 3 vai (`may_quet_kho`, `thu_kho`, `nv_mua_hang`) × 6 đường gọi *Validate* phiếu giao khách và 2 vai × 4 đường gọi *Apply* đều bị từ chối; `dieu_phoi`, `quan_ly_kho` làm được; `thu_kho` vẫn *Validate* được phiếu nhập và phiếu trả nhà cung cấp.

`check_portal.py --src <database>` kiểm lại portal (đọc chuyến, xe qua `portal_api`) trên cùng database.

## Bảo mật

`scripts/setup_security.py` cấu hình hai việc, chạy lại không đổi gì nếu đã đúng. `rebuild_main_db.py` gọi script này đầu bước 4 và kiểm lại ở bước 5.

~~~bash
python3 scripts/setup_security.py --db <database>
~~~

**Mật khẩu tối thiểu 10 ký tự.** Module `auth_password_policy` của Odoo, tham số `auth_password_policy.minlength` = 10 (*Settings > General Settings > Permissions > Minimum Password Length*). Odoo kiểm mỗi khi đặt hoặc đổi mật khẩu, qua giao diện hay XML-RPC. Mật khẩu đặt từ trước khi bật không bị kiểm lại, nên tài khoản cũ có mật khẩu ngắn vẫn đăng nhập được cho tới lần đổi sau. Portal cũng đòi 10 ký tự khi khách đổi mật khẩu. Vì vậy trong `rebuild_main_db.py` bước bảo mật chạy trước khi tạo tài khoản: biến `*_PASSWORD` trong `.env` ngắn hơn 10 ký tự thì bước 4 dừng.

**Nhật ký thay đổi.** Module OCA `auditlog`, mỗi model một rule ở trạng thái *Subscribed*, ghi tạo, sửa, xóa; không ghi đọc và xuất file:

| Model | Nghĩa |
| --- | --- |
| `sale.order` | Đơn bán |
| `purchase.order` | Đơn mua |
| `account.move` | Hóa đơn, bút toán |
| `stock.lot` | Lô hàng (hạn dùng, ngày cảnh báo) |
| `product.template` | Sản phẩm (giá, thuế, hạn dùng) |
| `res.partner` | Khách hàng, nhà cung cấp (hạn mức nợ, điều khoản thanh toán) |

Kiểu *Fast log*: chỉ ghi các trường được gửi lên khi tạo hoặc sửa, không so toàn bộ bản ghi trước và sau. Kiểu *Full log* ghi cả trường tính toán nhưng làm chậm xác nhận đơn và nhập kho. Xem nhật ký ở *Settings > Technical > Audit > Logs* (bật Developer mode), hoặc trên từng bản ghi: *Action > View logs*. Người xem được là nhóm *Auditlog User*; admin có sẵn vì nhóm *Settings* kéo theo *Auditlog Manager*. Các tài khoản nghiệp vụ không thuộc nhóm này.
