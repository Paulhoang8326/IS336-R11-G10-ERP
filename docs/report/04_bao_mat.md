# Bảo mật và phân quyền

Dùng cho: 4.1, 4.2 hoặc một mục mới của chương 4. Báo cáo hiện chưa có mục này.

Mỗi phần tách rõ **Đã có** và **Đề xuất** (chưa có). "Đã có" tính trên `main` và `pl_moc` sau khi nâng cấp ngày 26/12/2026. Không ghi mật khẩu trong tài liệu.

## 1. Tài khoản và vai trò

| Tài khoản | Vai trò | Nhóm quyền Odoo |
| --- | --- | --- |
| `giam_doc` | Giám đốc: duyệt mua, xem bán hàng, kho, hóa đơn và dashboard | Purchase, Sales, Inventory / Administrator, đọc Invoicing |
| `nv_mua_hang` | NV mua hàng | Purchase / User, Inventory / User |
| `ql_ban_hang` | Quản lý bán hàng, duyệt công nợ | Sales / Administrator |
| `nv_kinh_doanh` | NV kinh doanh | Sales / User: Own Documents Only |
| `ke_toan` | Kế toán | Invoicing / Administrator, xem mọi đơn bán, Purchase / User |
| `thu_kho` | Thủ kho: nhận, soạn, đếm | Inventory / User |
| `dieu_phoi` | Điều phối: lập tuyến, xác nhận đã giao | Điều phối giao hàng (kéo theo Inventory / User) |
| `quan_ly_kho` | Quản lý kho: duyệt kiểm kê, cấu hình | Inventory / Administrator |
| `may_quet_kho` | Điện thoại quét, dùng chung cho kho | Máy quét kho (kéo theo Inventory / User) |
| `portal_api` | Tài khoản kỹ thuật của portal | Sales / User: All Documents, Inventory / User, Invoicing |
| `admin` | Quản trị | Mọi nhóm Administrator |
| 3 tài khoản `...@portal-demo.test` | Khách hàng | Portal |

`ke_toan`, `thu_kho`, `dieu_phoi`, `quan_ly_kho` do `scripts/setup_roles.py` tạo. Trên `pl_moc`, bốn tài khoản này phải được đặt mật khẩu rồi mới đăng nhập được.

## 2. Ma trận vai trò và quyền

Bảng quyền theo từng loại dữ liệu, sinh từ quyền thật bằng `scripts/quyen_vai_tro.py`: [phan_quyen.md](../phan_quyen.md#ma-trận-vai-trò-x-chức-năng).

Quyền theo thao tác, đã thử bằng tài khoản của từng vai trò ngày 25/12/2026:

| Thao tác | Ai làm được | Người khác thì |
| --- | --- | --- |
| Duyệt đơn mua | `giam_doc`, `admin` | Đơn vẫn *To Approve* |
| Sửa tăng đơn mua đã duyệt | `giam_doc`, `admin` | Báo lỗi, đơn giữ nguyên |
| Duyệt, từ chối công nợ | `ql_ban_hang`, `giam_doc`, `admin` | Báo lỗi quyền |
| Lập, xác nhận kế hoạch giao | `dieu_phoi`, `quan_ly_kho`, `giam_doc`, `admin` | Báo lỗi quyền |
| *Validate* phiếu giao khách | `dieu_phoi`, `quan_ly_kho`, `giam_doc`, `admin` | Báo lỗi quyền, kể cả gọi API |
| *Validate* phiếu nhập | Mọi vai có Inventory / User | Báo lỗi quyền |
| *Apply* kiểm kê | `quan_ly_kho`, `giam_doc`, `admin` | Báo lỗi quyền, số đếm vẫn giữ |

Nhờ vậy có phân tách trách nhiệm: người soạn không tự ghi đã giao, người đếm không tự duyệt chênh lệch, người mua không tự duyệt đơn.

**Điểm yếu còn lại**

1. `giam_doc`, `nv_mua_hang` có quyền trên hóa đơn và bút toán, do nhóm Purchase chuẩn của Odoo. `giam_doc` còn sửa được đơn bán và phiếu kho, vì Odoo chỉ mở dashboard cho nhóm Administrator.
2. `portal_api` có quyền rộng. Nếu lộ mật khẩu của tài khoản này thì dữ liệu của mọi khách bị lộ.
3. Nhiều người dùng chung `may_quet_kho`, nên lịch sử không cho biết ai đã quét.
4. Thủ kho sửa được *Expiration Date* của lô trên Odoo. Việc sửa có ghi nhật ký.

## 3. Mật khẩu và đăng nhập

| | Đã có | Đề xuất |
| --- | --- | --- |
| Lưu mật khẩu | Odoo lưu dạng băm. Mật khẩu cho script nằm trong `.env`, không đưa lên Git | |
| Độ dài tối thiểu | 10 ký tự, cả Odoo (`auth_password_policy`) và portal | |
| Xác thực hai lớp | Module `auth_totp` đã cài, chưa tài khoản nào bật | Bắt buộc cho `admin`, `giam_doc`, kế toán. Mật khẩu ngắn đặt từ trước không bị kiểm lại, phải tự đổi |
| Đăng ký tự do | Đã tắt trên server Azure ngày 26/12/2026. `pl_moc` trên máy nhóm còn bật. Đặt lại mật khẩu qua email còn bật ở cả hai nơi | Tắt trên mọi database mở ra Internet |
| Chống thử mật khẩu | Portal: 5 lần mỗi phút cho mỗi IP | Thêm giới hạn cho trang đăng nhập Odoo |
| Phiên đăng nhập portal | Cookie httpOnly, 12 giờ. Thu hồi quyền có hiệu lực trong khoảng 1 phút | Trên server, `COOKIE_SECURE` đã bật: cookie chỉ gửi qua HTTPS |

**Cần xử lý**: mật khẩu của 3 khách demo từng nằm trong `portal/backend/.env.example` và vẫn còn trong lịch sử Git của repo công khai. File đã thay bằng placeholder, và trên server Azure đã đổi cả tên đăng nhập lẫn mật khẩu của 3 khách này. Trên `pl_moc` ở máy nhóm vẫn phải đổi.

## 4. Mạng

**Đã có**

- Odoo và portal chỉ nghe ở `127.0.0.1`. PostgreSQL không mở cổng ra ngoài.
- Khi quét bằng điện thoại, Caddy mở HTTPS trong mạng Wi-Fi, chặn trang quản lý database và API XML-RPC, JSON-RPC.
- Portal lọc mọi dữ liệu theo khách đang đăng nhập. Xem đơn của khách khác thì báo không tìm thấy.

**Đã có trên server Azure** (từ 26/12/2026)

- HTTPS công khai với chứng chỉ Let's Encrypt, HTTP tự chuyển sang HTTPS.
- Tường lửa chỉ mở cổng 22, 80, 443. SSH chỉ nhận key, không nhận mật khẩu.
- Từ Internet, trang quản lý database và API XML-RPC, JSON-RPC trả lỗi 403. Danh sách database đã tắt.
- Mật khẩu PostgreSQL, mật khẩu chủ của Odoo và khóa JWT sinh mới trên server, không dùng chung với máy nhóm.
- GitHub Actions dùng một SSH key riêng, tách khỏi key của thành viên.

Cách cấu hình: [deploy.md](../deploy.md).

**Chưa có**: cổng 22 đang mở cho mọi địa chỉ IP, vì máy chạy GitHub Actions không có IP cố định.

## 5. Lịch sử thao tác (audit trail)

**Đã có**

- Chatter trên đơn bán, đơn mua, phiếu kho, hóa đơn: đổi trạng thái, ai đổi, lúc nào.
- Duyệt hoặc từ chối công nợ được ghi vào chatter kèm lý do.
- *Moves History* ghi mọi lần hàng di chuyển theo lô, ô.
- Mọi bản ghi có người tạo, người sửa cuối.
- Nhật ký `auditlog` ghi tạo, sửa, xóa đơn bán, đơn mua, hóa đơn, lô, sản phẩm, đối tác: ai, lúc nào, giá trị mới.
- Có menu *Invoicing > Reporting > Management > Audit Trail*, nhưng tùy chọn *Audit Trail* của công ty đang tắt.

**Chưa có**: giá trị trước khi sửa. Nhật ký chạy ở kiểu *Fast log* cho nhẹ nên chỉ ghi giá trị được gửi lên.

**Đề xuất**: thêm nhật ký cho quyền người dùng (`res.users`, `res.groups`).

## 6. Backup và khôi phục

**Đã có**

- `scripts/backup.sh <db>` sao lưu database và file đính kèm vào `backups/`. `scripts/restore.sh` khôi phục, hỏi lại trước khi ghi đè. Có bản `.ps1` cho Windows.
- Đã sao lưu thật nhiều lần từ 06/11/2026 đến 18/12/2026, chạy tay hoặc do `rebuild_main_db.py` gọi.
- Đã thử khôi phục ngày 25/12/2026: sao lưu `pl_moc` (`pl_moc_20261225_152726`, 9 MB) mất khoảng 1 giây, khôi phục sang database tạm khoảng 3 giây. Database tạm mở được trang đăng nhập; số báo giá, lô, tồn, bút toán, giá trị tồn và số file đính kèm khớp bản gốc. Dữ liệu thật của công ty lớn hơn nhiều nên thời gian sẽ dài hơn.
- `scripts/deploy.sh` tự sao lưu trước khi cập nhật, giữ 14 bản. Đã chạy thật trên server Azure từ 26/12/2026.

**Chưa có**

- Lịch sao lưu tự động.
- Bản sao ở máy khác. Hỏng máy là mất cả database lẫn backup.

**Đề xuất**

1. Sao lưu `pl_moc` trước mỗi lần gộp nhánh hoặc dựng lại.
2. Sao lưu tự động mỗi đêm, chép một bản sang nơi khác, mã hóa.
3. Thử khôi phục mỗi tháng và ghi lại thời gian.

TODO: cần bổ sung - mức mất dữ liệu tối đa công ty chấp nhận.
