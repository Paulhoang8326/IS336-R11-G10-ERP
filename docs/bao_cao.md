# Báo cáo

Mỗi nghiệp vụ mua, kho, bán, công nợ xem ở đâu và ai xem được. Báo cáo kế toán dùng module OCA `account_financial_report` (cài bởi `rebuild_main_db.py`), còn lại là báo cáo sẵn của Odoo 18 Community. Dữ liệu để báo cáo có số liệu: [Dữ liệu lịch sử](#dữ-liệu-lịch-sử).

Cột **Ai xem** tính từ quyền thật trên `pl_moc_new` (18/12/2026): tài khoản thấy menu khi thuộc nhóm của menu đó và của mọi menu cha. `admin` thấy tất cả nên không ghi lại. `quan_ly_kho` (thêm ngày 25/12/2026) là Inventory / Administrator nên thấy mọi menu kho. `giam_doc` từ 28/12/2026 thấy mọi báo cáo trong các bảng dưới và cả 4 dashboard (*Sales*, *Product*, *Warehouse Metrics*, *Invoicing*), nên không ghi lại ở từng dòng. Vai trò và nhóm: [phan_quyen.md](phan_quyen.md).

## Mua hàng

| Báo cáo | Menu | Dùng để | Ai xem |
| --- | --- | --- | --- |
| Purchase Analysis | *Purchase > Reporting > Purchase* | Giá trị mua theo NCC, sản phẩm, tháng; số lượng đặt, đã nhận, đã lên hóa đơn (pivot, biểu đồ) | `giam_doc` |
| Đơn mua | *Purchase > Orders > Requests for Quotation*, bộ lọc *To Approve*; *Purchase > Orders > Purchase Orders*, bộ lọc *Waiting Bills* | Đơn chờ Giám đốc duyệt, đơn đã nhận chưa có hóa đơn NCC | `giam_doc`, `nv_mua_hang`, `ke_toan` |
| Replenishment | *Inventory > Operations > Procurement > Replenishment* | Mã dưới Min, số gợi ý đặt theo quy tắc Min/Max | `nv_mua_hang` |
| Hóa đơn NCC | *Invoicing > Vendors > Bills* | Hóa đơn NCC theo hạn trả, còn nợ NCC | `ke_toan` |
| Công nợ phải trả | *Invoicing > Reporting > OCA accounting reports > Aged Partner Balance* (chọn tài khoản phải trả) | Nợ NCC theo tuổi | `ke_toan` |

## Kho

| Báo cáo | Menu | Dùng để | Ai xem |
| --- | --- | --- | --- |
| Stock | *Inventory > Reporting > Stock* | Tồn theo sản phẩm, ô, lô; tồn tại một ngày | chỉ Inventory / Administrator |
| Moves History, Moves Analysis | *Inventory > Reporting > Moves History*, *Moves Analysis* | Nhập, xuất từng dòng theo ngày, lô, ô | chỉ Inventory / Administrator |
| Valuation | *Inventory > Reporting > Valuation* | Giá trị tồn (FIFO) | chỉ Inventory / Administrator |
| Lô và hạn dùng | *Inventory > Products > Lots/Serial Numbers*, bộ lọc *Expiration Alerts* | Lô cận date (còn dưới 40% hạn dùng của sản phẩm), hạn dùng, ngày cảnh báo | `thu_kho`, `dieu_phoi`, `nv_mua_hang`, `may_quet_kho` |
| Kiểm kê | *Inventory > Operations > Adjustments > Physical Inventory*, bộ lọc *Expiration Alerts* | Tồn từng ô, lô; đếm và chênh lệch | `thu_kho`, `dieu_phoi`, `nv_mua_hang`, `may_quet_kho` |
| Kế hoạch giao hàng, phiếu xếp hàng | *Inventory > Delivery Planning > Delivery Plans*; trên chuyến bấm *Print* (Loading Sheet) | Chuyến theo xe, tải, km, thứ tự điểm giao | xem: `thu_kho`, `dieu_phoi`, `nv_mua_hang`, `may_quet_kho`; lập: `dieu_phoi` |

Thủ kho (Inventory / User) không thấy menu *Inventory > Reporting* vì Odoo 18 chỉ mở menu này cho Inventory / Administrator. Thủ kho xem tồn ở *Inventory > Products > Products* (cột *On Hand*), lô và kiểm kê như trên. Muốn thủ kho xem *Stock* và *Moves History* thì phải cấp Inventory / Administrator (kèm quyền sửa cấu hình kho) hoặc thêm menu riêng trong module của nhóm; chưa làm.

## Bán hàng

| Báo cáo | Menu | Dùng để | Ai xem |
| --- | --- | --- | --- |
| Sales Analysis | *Sales > Reporting > Sales* (và *Customers*, *Products*, *Salespersons*) | Doanh số theo tuần, khách, nhóm khách, sản phẩm, NVKD | `ql_ban_hang` |
| Đơn cần lập hóa đơn | *Sales > To Invoice > Orders to Invoice* | Đơn đã giao chưa có hóa đơn | `ql_ban_hang`, `nv_kinh_doanh` (đơn của mình), `ke_toan` |
| Đơn chờ duyệt công nợ | *Sales > Orders > Quotations*, bộ lọc *Pending Credit Approval* (tiếng Việt: Chờ duyệt công nợ) | Đơn bị giữ vì vượt hạn mức hoặc nợ quá hạn, kèm lý do | `ql_ban_hang`, `nv_kinh_doanh` (đơn của mình), `ke_toan` |

## Công nợ phải thu

| Báo cáo | Menu | Dùng để | Ai xem |
| --- | --- | --- | --- |
| Aged Partner Balance (tuổi nợ) | *Invoicing > Reporting > OCA accounting reports > Aged Partner Balance* | Nợ từng khách theo nhóm: chưa đến hạn, 1-30, 31-60, 61-90, 91-120, trên 120 ngày | `ke_toan` |
| Open Items | *... > OCA accounting reports > Open Items* | Từng hóa đơn còn nợ tại một ngày | `ke_toan` |
| General Ledger, Trial Balance | *... > OCA accounting reports > General Ledger*, *Trial Balance* | Sổ cái, cân đối phát sinh (tài khoản 131) | `ke_toan` |
| Invoice Analysis | *Invoicing > Reporting > Management > Invoice Analysis* | Doanh thu đã lên hóa đơn theo khách, tháng | `ke_toan` |
| Hóa đơn, thanh toán | *Invoicing > Customers > Invoices* (bộ lọc *Overdue*), *Payments* | Hóa đơn quá hạn, tiền đã thu | `ke_toan` |
| Công nợ của khách | Portal khách hàng, trang Công nợ (`/api/debt-summary`) | Khách tự xem tổng nợ, hóa đơn quá hạn, tải PDF | từng khách, chỉ của mình |

Báo cáo OCA mở bằng wizard: chọn ngày (*Date at*), *Receivable Accounts Only*, rồi *View* (HTML), *Export PDF* hoặc *Export XLSX*. Lần in đầu tiên Odoo hỏi chọn mẫu in (*Configure your document layout*).

## Dữ liệu lịch sử

Database chính dựng từ seed chỉ có báo giá của ngày mốc, nên báo cáo bán hàng và công nợ trống. `scripts/seed_history.py` tạo vài tuần đơn đã giao, đã xuất hóa đơn, lùi ngày về quá khứ. Chỉ chạy trên `pl_demo` (hoặc `pl_demo_<tên>`, trừ `pl_demo_clean`) đã nhân bản từ `pl_moc`: database phải có tham số `pl_demo.kich_ban` (do `make_demo_db.py` ghi) hoặc `pl_seed_history.nguon` (do `--tao-lai` ghi). Gọi trên `pl_moc`, `pl_moc_new` hay database khác thì script dừng, mã thoát 2.

~~~bash
python3 scripts/seed_history.py                 # ghi vào pl_demo có sẵn
python3 scripts/seed_history.py --tao-lai       # xóa pl_demo, nhân bản lại từ pl_moc rồi ghi
~~~

| Tham số | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `--db` | `pl_demo` | Database đích |
| `--tao-lai`, `--src` | `pl_moc` | Xóa `--db` rồi nhân bản lại từ `--src` |
| `--so-tuan` | 5 | Số tuần lịch sử, 4 đến 6 |
| `--den-ngay` | hôm nay | Lịch sử dừng trước ngày này; cũng là ngày tính quá hạn |
| `--seed` | 336 | Hạt giống ngẫu nhiên |

Script làm:

1. Mỗi tuần 2 ngày giao (thứ Ba, thứ Sáu), mỗi ngày 3-4 đơn, mỗi đơn một khách khác nhau, 2-3 dòng, 1-3 thùng mỗi dòng. Đơn có số tham chiếu khách `LS<yyyymmdd>-<nn>`.
2. Xác nhận, giữ hàng FEFO theo hạn dùng tối thiểu của khách tại ngày giao, giao đúng số đã giữ (thiếu thì bỏ phần thiếu, không tạo backorder), lùi ngày.
3. Hóa đơn theo số đã giao, ngày hóa đơn = ngày giao, hạn theo điều khoản thanh toán của khách.
4. Thu tiền một phần: đơn *Trả ngay* phần lớn thu ngay ngày giao; đơn đã quá hạn khoảng một nửa thu trước hạn; đơn chưa đến hạn ít đơn trả sớm. Mỗi nhóm đã trả, chưa đến hạn, quá hạn có ít nhất 3 hóa đơn.
5. In tóm tắt theo nhóm, kiểm không có tồn âm, mở báo cáo tuổi nợ như người dùng (đăng nhập web, wizard, HTML) và kiểm đủ các khách quá hạn có trong báo cáo.

Giữ an toàn cho dữ liệu khác:

- Chỉ lấy hàng rảnh (tồn trừ phần đã giữ cho đơn khác), theo đúng lô FEFO sẽ giữ: không làm âm tồn, không lấy hàng của đơn đang chờ giao.
- Không đụng khách và sản phẩm của kịch bản demo (đọc từ `pl_demo.kich_ban`), khách demo của portal (`portal/backend/.env.example`) và 15 mã có quy tắc tồn Min/Max, để màn hình Replenishment không đổi.
- Bỏ khách có hạn mức dưới 15 triệu, để đơn lịch sử không vướng giữ đơn công nợ.
- Chạy lại khi đã có đơn `LS...` thì không tạo thêm, chỉ in tóm tắt và kiểm lại báo cáo.

**Tái lập.** Cùng database nguồn, cùng `--den-ngay`, `--so-tuan`, `--seed` thì ra cùng đơn, cùng khách, cùng sản phẩm, số lượng, số tiền, ngày hóa đơn, hạn và trạng thái trả. Đã thử: hai bản nhân bản từ cùng `pl_demo`, chạy riêng, so 32 đơn giống hệt.

### Ngày Odoo không cho lùi

| Ngày | Odoo làm gì | Script xử lý | Ảnh hưởng |
| --- | --- | --- | --- |
| `create_date`, `write_date` của mọi bản ghi (đơn, phiếu, hóa đơn, thanh toán) | Luôn là lúc ghi, không sửa được qua ORM | Không lùi được | Bộ lọc, sắp xếp theo *Created on* ra ngày chạy script |
| `stock.valuation.layer.create_date` (lớp định giá tồn) | Như trên | Không lùi được. Bút toán kho STJ thì lùi được bằng context `force_period_date` | *Inventory > Reporting > Valuation* và giá trị tồn tại một ngày quá khứ tính theo ngày chạy script, không theo ngày giao |
| `stock.picking.scheduled_date` của phiếu đã xong | Báo lỗi *You cannot change the Scheduled Date on a done or cancelled transfer* | Đặt `commitment_date` của đơn = ngày giao trước khi xác nhận, nên ngày dự kiến đã đúng từ đầu | Không |
| Chatter, tracking, nhật ký auditlog | Ghi giờ thật | Không lùi được | Lịch sử trên đơn, hóa đơn và *Audit > Logs* hiện ngày chạy script |
| Số chứng từ (`S000xx`, `PL/OUT/xxxxx`, `INV/2026/xxxxx`) | Đánh theo thứ tự tạo, không theo ngày | Tạo theo thứ tự ngày giao | Hóa đơn lịch sử có số lớn hơn hóa đơn đã có trong `pl_demo` dù ngày sớm hơn; Odoo vẫn cho post |

Các ngày Odoo ghi đè nhưng sửa lại được sau đó: `sale.order.date_order` (Odoo đặt bằng giờ bấm xác nhận), `stock.picking.date_done`, `stock.move.date`, `stock.move.line.date` (giờ validate). Script ghi lại về ngày giao ngay sau khi xác nhận, validate; *Effective Date* của đơn tính lại theo `date_done`. Ngày hóa đơn, ngày bút toán, ngày thanh toán đặt được trước khi post, Odoo không chặn vì database chưa khóa sổ.

### Đã chạy

Ngày 18/12/2026, `--den-ngay` 2026-12-18, `--so-tuan` 5, `--seed` 336, trên `pl_demo` có sẵn (dựng bằng `make_demo_db.py` từ `pl_moc` ngày 10/12; sao lưu trước ở `backups/pl_demo_20261218_234937`). Script cài thêm `account_financial_report`, tạo 32 đơn của 32 khách, 10 ngày giao từ 10/11 đến 11/12/2026, không dòng nào giao thiếu, không tồn âm:

| Nhóm | Số hóa đơn | Tổng tiền | Còn phải thu |
| --- | --- | --- | --- |
| Đã trả | 16 | 67.392.689 | 0 |
| Chưa đến hạn | 6 | 32.413.180 | 32.413.180 |
| Quá hạn | 10 | 44.744.987 | 44.744.987 |

Báo cáo tuổi nợ ngày 18/12/2026 trên `pl_demo` (gồm cả 2 hóa đơn của kịch bản demo): tổng phải thu 120.314.967 ₫, chưa đến hạn 58.187.380 ₫, 1-30 ngày 42.044.771 ₫, 31-60 ngày 20.082.816 ₫; đủ 10 khách quá hạn. Chạy lại lần hai không tạo thêm đơn.
