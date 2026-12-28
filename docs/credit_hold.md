# Giữ đơn chờ duyệt công nợ (`pl_credit_hold`)

Module `custom_addons/pl_credit_hold` hiện thực nhánh xử lý công nợ trong BPMN bán hàng TO-BE: **khi khách hàng vượt hạn mức công nợ hoặc có hóa đơn quá hạn, đơn bán không bị chặn cứng mà được giữ lại ở trạng thái báo giá chờ Quản lý bán hàng duyệt**.

Odoo 18 Community mặc định chỉ hiển thị cảnh báo `sale.order.partner_credit_warning` (dải vàng trên báo giá khi bật *Sales Credit Limit*, `account_use_credit_limit = True`) mà không giữ đơn khi bấm *Confirm* và không xét hóa đơn quá hạn.

## Điều kiện giữ đơn

Khi xác nhận một báo giá (`sale.order.action_confirm`, trạng thái `draft` hoặc `sent`, `pl_credit_state != 'approved'`), module đánh giá đồng thời hai điều kiện trên `partner_id.commercial_partner_id` (công ty mẹ / pháp nhân của khách hàng):

1. **Vượt hạn mức công nợ**:
   - Công ty đang bật `account_use_credit_limit = True`.
   - Khách hàng (commercial partner) có hạn mức dương (`credit_limit > 0`, theo cơ chế company-dependent của Odoo 18: dùng hạn mức riêng khi `use_partner_credit_limit = True`, hoặc tự rơi về hạn mức mặc định công ty `account_default_credit_limit` nếu đặt).
   - Công nợ dự kiến vượt hạn mức:
     `partner.credit + partner.credit_to_invoice + (order.amount_total / order.currency_rate) > partner.credit_limit`.
     - `credit`: công nợ đã ghi sổ (hóa đơn đã post chưa thu).
     - `credit_to_invoice`: các đơn bán đã xác nhận nhưng chưa xuất hóa đơn (Odoo tính bằng tổng `amount_to_invoice` của đơn `sale` của khách, chỉ khi công ty bật hạn mức). Đơn đang xác nhận còn là báo giá nên không nằm trong đó: đơn hiện tại chỉ cộng một lần. Gọi trên đơn đã `sale` thì phần của chính đơn đó được trừ ra.
     - Xác nhận nhiều đơn của cùng khách trong một lần bấm: Odoo chỉ xác nhận sau khi xét hết các đơn, nên đơn đi trước trong lô chưa vào `credit_to_invoice`; module cộng dồn các đơn đi trước (đơn sạch, đơn đã duyệt, đơn quản lý xác nhận thẳng) vào phần chưa xuất hóa đơn của đơn sau.
2. **Có hóa đơn quá hạn**:
   - Tồn tại ít nhất một chứng từ `account.move` thuộc cùng công ty và cùng `commercial_partner_id` thỏa:
     - `move_type = 'out_invoice'`
     - `state = 'posted'`
     - `payment_state` không thuộc `('paid', 'in_payment', 'reversed')`
     - `invoice_date_due < hôm nay` (theo ngày ngữ cảnh của Odoo, `fields.Date.context_today`).

Đơn dính ít nhất một trong hai điều kiện sẽ kích hoạt luồng duyệt công nợ.

## Vai trò và luồng xử lý

Hai tài khoản bán hàng chuẩn và *Salesperson* của khách được cấu hình bằng `scripts/setup_sales.py` (idempotent, theo mẫu `scripts/setup_purchase.py`):

| Tài khoản | Nhóm quyền | Quyền trong luồng công nợ |
| --- | --- | --- |
| `nv_kinh_doanh` (NV kinh doanh) | `sales_team.group_sale_salesman` (không thuộc manager) | Xác nhận đơn sạch → `sale`. Xác nhận đơn dính điều kiện → giữ đơn chờ duyệt (`pending`), không thể tự bấm *Duyệt* hay *Từ chối*. |
| `ql_ban_hang` (Quản lý bán hàng); `giam_doc` cũng có nhóm này | `sales_team.group_sale_manager` | Nhận To-Do activity khi có đơn bị giữ; thấy nút *Duyệt* / *Từ chối* trên đơn `pending`; tự bấm *Confirm* trên đơn vi phạm thì xác nhận thẳng và ghi chú chatter. |

### Luồng chi tiết

Đơn có dòng số lượng âm không lưu được, có dòng bằng 0 thì không xác nhận được, kể cả với Quản lý bán hàng.

1. **NV kinh doanh bấm Xác nhận (`action_confirm`)**:
   - **Thiếu hàng**: nút *Confirm* trên form hỏi lại trước ([fefo_pick.md](fefo_pick.md#cảnh-báo-khi-bán-nhiều-hơn-hàng-giao-được)), chọn *Confirm Anyway* thì mới xét công nợ như dưới. Đơn bị giữ thì lịch sử chưa ghi thiếu hàng, duyệt xong mới ghi.
   - **Đơn không vi phạm**: chạy thẳng `super().action_confirm()` → `state = 'sale'`, `pl_credit_state = 'none'`, tạo phiếu xuất và giữ lô FEFO (`pl_fefo_pick`) bình thường.
   - **Đơn vi phạm (vượt hạn mức và/hoặc quá hạn)**:
     - Ghi `pl_credit_state = 'pending'` và `pl_credit_reason` (ghi rõ số tiền vượt hạn mức và/hoặc số hóa đơn quá hạn + tổng tiền quá hạn). Lý do vượt hạn mức tách ba phần: *Vượt hạn mức công nợ X (nợ hiện tại A + đơn đã xác nhận chưa xuất hóa đơn B + đơn này C = T > hạn mức L).*
     - Ghi log vào chatter của đơn.
     - Tạo `mail.activity` loại *To-Do* (`mail.mail_activity_data_todo`, đánh dấu `pl_credit_hold = True`) cho mọi user nội bộ đang hoạt động thuộc `sales_team.group_sale_manager` (không tạo trùng nếu bấm lại).
     - **Không** xác nhận đơn đó và **không** raise exception (tránh rollback trạng thái và activity); trả về `display_notification` cho người bấm.
   - **Xác nhận nhiều đơn một lần**: mỗi đơn được đánh giá độc lập; chỉ các đơn vi phạm bị giữ, các đơn sạch vẫn xác nhận bình thường.
   - **Đơn từ Customer Portal**: được tạo ở trạng thái nháp (`draft`, `origin = 'Portal'`) gán cho NVKD; khi NVKD xác nhận sẽ đi qua đúng cùng luồng `action_confirm`.
2. **Quản lý bán hàng xử lý đơn `pending`**:
   - **Duyệt (`action_pl_credit_approve`)**: đặt `pl_credit_state = 'approved'`, ghi chatter, đóng toàn bộ To-Do activity giữ công nợ của đơn, rồi gọi `action_confirm()` để xác nhận đơn và tạo phiếu xuất/giữ lô FEFO. Nút *Approve Credit* gọi `action_pl_credit_approve_ask`: thiếu hàng thì hỏi lại trước, chọn *Back to Quotation* thì đơn vẫn `pending`.
   - **Từ chối (`action_pl_credit_reject`)**: đặt `pl_credit_state = 'rejected'`, ghi chatter, đóng To-Do activity, rồi hủy đơn (`action_cancel` với `disable_cancel_warning=True`).
3. **Quản lý bán hàng tự bấm Xác nhận (`action_confirm`)**:
   - Xác nhận thẳng sang `sale`; nếu đơn vi phạm điều kiện công nợ thì ghi thêm một ghi chú chatter nêu rõ lý do.
4. **Giao diện**:
   - Ribbon màu trên form đơn bán cho trạng thái *Chờ duyệt công nợ*, *Đã duyệt công nợ*, *Từ chối công nợ* kèm badge và lý do giữ đơn.
   - Cột badge *Duyệt công nợ* và bộ lọc *Chờ duyệt công nợ* (`pl_credit_state = 'pending'`) trên cả danh sách Báo giá và Đơn bán.

## Thiết lập và kiểm tra

### Tạo tài khoản bán hàng

~~~bash
python3 scripts/setup_sales.py --db pl_moc
~~~

Mật khẩu đọc từ biến môi trường `QL_BAN_HANG_PASSWORD` và `NV_KINH_DOANH_PASSWORD` (không in ra màn hình, không commit). Nếu chưa đặt biến môi trường, tài khoản được tạo nhưng chưa đặt mật khẩu.

### Unit test (Python thuần, không cần Odoo)

~~~bash
python3 -m unittest discover -s custom_addons/pl_credit_hold/tests -v
~~~

### Kiểm tra đầu cuối trên bản nhân bản của `pl_moc`

~~~bash
python3 scripts/check_credit_hold.py          # nhân bản pl_moc -> pl_credit_hold_check, chạy 9 case, xóa DB check
python3 scripts/check_credit_hold.py --src pl_moc_new   # kiểm database vừa dựng
python3 scripts/check_credit_hold.py --keep   # giữ pl_credit_hold_check để xem trên giao diện
~~~

9 case được kiểm tra qua XML-RPC đúng vai trò:
1. NVKD xác nhận đơn trong hạn mức, không nợ quá hạn → `sale`, `pl_credit_state = none`.
2. NVKD xác nhận đơn vượt hạn mức → giữ ở `draft`/`sent`, `pending`, có lý do, có To-Do activity cho quản lý, trả `display_notification`, NVKD không tự duyệt được.
3. Quản lý bấm *Duyệt* → `sale`, `approved`, đóng activity; phiếu xuất Ready và lô giữ thỏa FEFO/hạn dùng tối thiểu (`pl_fefo_pick`).
4. Khách có hóa đơn quá hạn nhưng chưa vượt hạn mức → `pending` với lý do nợ quá hạn.
5. Quản lý bấm *Từ chối* → `cancel`, `rejected`, đóng activity, không sinh phiếu xuất.
6. Quản lý tự xác nhận đơn vượt hạn mức → `sale` ngay, có ghi chú chatter.
7. NVKD xác nhận nhiều đơn một lần (1 dính, 1 sạch) → chỉ đơn dính bị giữ, đơn sạch sang `sale`.
8. NVKD xác nhận lần lượt 3 đơn của cùng một khách chưa có nợ, mỗi đơn khoảng 40% hạn mức → 2 đơn đầu `sale` (chưa xuất hóa đơn), đơn thứ 3 làm tổng vượt nên bị giữ `pending`; `credit_to_invoice` của khách bằng tổng 2 đơn đầu và lý do nêu đúng số đó.
9. Đơn đặt nhiều hơn hàng giao được → báo giá nêu đúng số đặt, giao được, thiếu; nút *Confirm* và *Approve Credit* hỏi lại; `action_confirm` qua API vẫn xác nhận ngay; số Odoo giữ khớp cảnh báo; lịch sử đơn ghi phần thiếu, đơn đang `pending` thì chưa.

Unit test có thêm: nhiều đơn liên tiếp và nhiều đơn một lần của cùng khách mà tổng vượt hạn mức, đơn hiện tại không bị tính hai lần (6 tr chưa xuất hóa đơn + 4 tr đơn này = đúng hạn mức 10 tr thì không giữ), lý do tách riêng phần chưa xuất hóa đơn.

**Đã chạy** ngày 18/12/2026 trên bản nhân bản của `pl_moc_new` (dựng bằng `rebuild_main_db.py --skip-swap`): 8/8 case pass. Case 8: khách KH0145 hạn mức 5.000.000 đ, ba đơn 7 thùng 1.918.728 đ; hai đơn đầu `sale`, đơn thứ ba bị giữ với lý do "nợ hiện tại 0 + đơn đã xác nhận chưa xuất hóa đơn 3.837.456 + đơn này 1.918.728 = 5.756.184 > hạn mức 5.000.000". Unit test: 26 test pass.

**Chạy lại** ngày 29/12/2026 trên bản khôi phục của `pl_moc`: 9/9 case pass.

**Với bộ đơn của ngày mốc**, ngày 25/12/2026 trên bản nhân bản: gán 81 báo giá cho `nv_kinh_doanh` rồi xác nhận lần lượt, 76 đơn thành *Sales Order*, **5 đơn bị giữ** vì vượt hạn mức (`DB20261029-006`, `-016`, `-032`, `-046`, `-081`). Mỗi khách trong bộ này chỉ có một đơn nên phần `credit_to_invoice` chưa làm thêm đơn nào bị giữ. Với từng đơn, công nợ dự kiến được so với cách tính độc lập (hóa đơn đã post + các đơn khác đã xác nhận + đơn này), trước và sau khi xác nhận: không lệch đơn nào, tức đơn đang xét chỉ được tính một lần. Admin và quản lý bán hàng xác nhận thì cả 81 đơn qua thẳng.

## Đơn giản hóa trong phạm vi đồ án

- **Không có ngày ân hạn (grace period)**: hóa đơn quá hạn ngay khi `invoice_date_due < hôm nay` (đến hạn đúng hôm nay chưa tính quá hạn).
- **Tính trên pháp nhân (`commercial_partner_id`)**: cả hạn mức (`credit_limit`), công nợ (`credit`) và hóa đơn quá hạn đều gộp theo `commercial_partner_id`, không tách hạn mức riêng cho từng địa chỉ giao hàng con.
- **Công thức hạn mức**: `credit` + `credit_to_invoice` + đơn hiện tại, quy đổi về tiền công ty. Hóa đơn nháp chưa post không tính vào `credit`; phần đó Odoo vẫn để trong `credit_to_invoice` của đơn cho tới khi hóa đơn được post.
