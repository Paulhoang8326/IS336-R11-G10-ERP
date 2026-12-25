# Bảo mật và phân quyền

Dùng cho: 4.1, 4.2 hoặc một mục mới của chương 4. Báo cáo hiện chưa có mục này.

Mỗi phần tách rõ **Đã có** (có trên `main` và `pl_moc`) và **Đề xuất** (chưa có). Không ghi mật khẩu trong tài liệu.

## 1. Tài khoản và vai trò

Đọc từ `pl_moc` ngày 25/12/2026.

| Tài khoản | Vai trò | Nhóm quyền Odoo |
| --- | --- | --- |
| `giam_doc` | Giám đốc, duyệt mua | Purchase / Administrator |
| `nv_mua_hang` | NV mua hàng | Purchase / User, Inventory / User |
| `ql_ban_hang` | Quản lý bán hàng, duyệt công nợ | Sales / Administrator |
| `nv_kinh_doanh` | NV kinh doanh | Sales / User: Own Documents Only |
| `may_quet_kho` | Điện thoại quét, dùng chung cho kho | Máy quét kho (kéo theo Inventory / User) |
| `portal_api` | Tài khoản kỹ thuật của portal | Sales / User: All Documents, Inventory / User, Invoicing |
| `admin` | Quản trị | Mọi nhóm Administrator |
| 3 tài khoản `...@portal-demo.test` | Khách hàng | Portal |

**Chưa có** tài khoản kế toán, thủ kho hoặc quản lý kho, điều phối. Trên `pl_moc`, `admin` đang làm các việc này.

## 2. Ma trận vai trò và quyền

Đo ngày 25/12/2026 bằng cách đăng nhập từng tài khoản trên bản nhân bản của `pl_moc` và hỏi Odoo quyền trên từng loại dữ liệu. Bản nhân bản có cùng nhóm quyền với `pl_moc`.

T: tạo, Đ: đọc, S: sửa, X: xóa, `-`: không có quyền.

| Dữ liệu | `giam_doc` | `nv_mua_hang` | `ql_ban_hang` | `nv_kinh_doanh` | `may_quet_kho` | `portal_api` | `admin` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Đơn mua | TĐSX | TĐSX | - | - | Đ | ĐS | TĐSX |
| Quy tắc Min/Max | TĐS | TĐS | Đ | Đ | Đ | Đ | TĐSX |
| Đơn bán | - | ĐS | TĐSX | TĐS | ĐS | TĐS | TĐSX |
| Hóa đơn, bút toán | TĐSX | TĐSX | Đ | Đ | - | TĐSX | TĐSX |
| Thanh toán | - | - | - | - | - | TĐSX | TĐSX |
| Phiếu kho | TĐSX | TĐSX | TĐSX | TĐS | TĐSX | TĐSX | TĐSX |
| Lô hàng | - | TĐSX | - | - | TĐSX | TĐSX | TĐSX |
| Tồn kho | Đ | TĐS | Đ | Đ | TĐS | TĐS | TĐS |
| Kế hoạch giao | - | TĐSX | - | - | TĐSX | TĐSX | TĐSX |
| Xe | - | Đ | - | - | Đ | Đ | TĐSX |
| Sản phẩm | TĐSX | Đ | TĐSX | Đ | Đ | Đ | TĐSX |
| Khách hàng, NCC | TĐS | Đ | TĐS | Đ | Đ | Đ | TĐSX |

Bảng trên là quyền theo loại dữ liệu. Hai lớp nữa thu hẹp quyền thật:

- **Luật theo bản ghi**: `nv_kinh_doanh` chỉ thấy đơn của mình. `may_quet_kho` không sửa được đơn bán, đơn mua dù bảng ghi có quyền sửa.
- **Quyền theo thao tác**:

| Thao tác | Ai làm được | Người khác thì |
| --- | --- | --- |
| Duyệt đơn mua | `giam_doc`, `admin` | Đơn vẫn *To Approve* |
| Duyệt, từ chối công nợ | `ql_ban_hang`, `admin` | Báo lỗi quyền |
| Apply kiểm kê | Mọi người có Inventory / User | Chưa chặn |

**Điểm yếu nhìn thấy từ bảng**

1. Máy quét, NV mua hàng tạo và xóa được kế hoạch giao.
2. Máy quét vừa đếm vừa Apply được chênh lệch kiểm kê.
3. `giam_doc`, `nv_mua_hang` có quyền trên hóa đơn và bút toán, do nhóm Purchase chuẩn của Odoo.
4. `portal_api` có quyền rộng. Nếu lộ mật khẩu của tài khoản này thì dữ liệu của mọi khách bị lộ.
5. Nhiều người dùng chung `may_quet_kho`, nên lịch sử không cho biết ai đã quét.

**Đề xuất**: thêm tài khoản kế toán, thủ kho, điều phối và nhóm quyền riêng cho kế hoạch giao. Nhánh `feature/security-reports` đã viết phần này, chưa gộp vào `main` và chưa cài lên `pl_moc`. Chặn Apply với người không phải quản lý kho thì chưa có ở nhánh nào.

## 3. Mật khẩu và đăng nhập

| | Đã có | Đề xuất |
| --- | --- | --- |
| Lưu mật khẩu | Odoo lưu dạng băm. Mật khẩu cho script nằm trong `.env`, không đưa lên Git | |
| Độ dài tối thiểu | Portal: 8 ký tự khi khách đổi mật khẩu. Odoo: chưa đặt | Cài `auth_password_policy`, đặt tối thiểu 10 ký tự (có ở nhánh `feature/security-reports`) |
| Xác thực hai lớp | Module `auth_totp` đã cài, chưa tài khoản nào bật | Bắt buộc cho `admin`, `giam_doc`, kế toán |
| Đăng ký tự do | Trang Odoo đang cho tự đăng ký và đặt lại mật khẩu | Tắt đăng ký tự do trước khi mở ra Internet |
| Chống thử mật khẩu | Portal: 5 lần mỗi phút cho mỗi IP | Thêm giới hạn cho trang đăng nhập Odoo |
| Phiên đăng nhập portal | Cookie httpOnly, 12 giờ. Thu hồi quyền có hiệu lực trong khoảng 1 phút | Bật `COOKIE_SECURE` khi có HTTPS |

**Cần xử lý**: mật khẩu của 3 khách demo nằm trong `portal/backend/.env.example`, file này có trong Git. Các tài khoản đó tồn tại trên `pl_moc`. Phải đổi mật khẩu hoặc thu hồi quyền portal trước khi mở hệ thống ra ngoài.

## 4. Mạng

**Đã có**

- Odoo và portal chỉ nghe ở `127.0.0.1`. PostgreSQL không mở cổng ra ngoài.
- Khi quét bằng điện thoại, Caddy mở HTTPS trong mạng Wi-Fi, chặn trang quản lý database và API XML-RPC, JSON-RPC.
- Portal lọc mọi dữ liệu theo khách đang đăng nhập. Xem đơn của khách khác thì báo không tìm thấy.

**Dự kiến** (có file cấu hình, chưa chạy): HTTPS công khai với chứng chỉ Let's Encrypt, tắt danh sách database trên server. Xem [deploy.md](../deploy.md).

## 5. Lịch sử thao tác (audit trail)

**Đã có**

- Chatter trên đơn bán, đơn mua, phiếu kho, hóa đơn: đổi trạng thái, ai đổi, lúc nào.
- Duyệt hoặc từ chối công nợ được ghi vào chatter kèm lý do.
- *Moves History* ghi mọi lần hàng di chuyển theo lô, ô.
- Mọi bản ghi có người tạo, người sửa cuối.
- Có menu *Invoicing > Reporting > Management > Audit Trail*, nhưng tùy chọn *Audit Trail* của công ty đang tắt.

**Chưa có**: nhật ký thay đổi từng trường, ví dụ ai sửa giá bán hay hạn mức nợ từ bao nhiêu thành bao nhiêu.

**Đề xuất**: cài `auditlog` của OCA cho giá, hạn mức, quyền người dùng, hóa đơn. Mã nguồn đã có trong `oca/server-tools`, cấu hình có ở nhánh `feature/security-reports`.

## 6. Backup và khôi phục

**Đã có**

- `scripts/backup.sh <db>` sao lưu database và file đính kèm vào `backups/`. `scripts/restore.sh` khôi phục, hỏi lại trước khi ghi đè. Có bản `.ps1` cho Windows.
- Đã sao lưu thật nhiều lần từ 06/11/2026 đến 18/12/2026, chạy tay hoặc do `rebuild_main_db.py` gọi.
- Đã thử khôi phục ngày 25/12/2026: sao lưu `pl_moc` (`pl_moc_20261225_152726`, 9 MB) mất khoảng 1 giây, khôi phục sang database tạm khoảng 3 giây. Database tạm mở được trang đăng nhập; số báo giá, lô, tồn, bút toán, giá trị tồn và số file đính kèm khớp bản gốc. Dữ liệu thật của công ty lớn hơn nhiều nên thời gian sẽ dài hơn.
- `scripts/deploy.sh` tự sao lưu trước khi cập nhật, giữ 14 bản. Phần này chưa chạy thật vì chưa có VPS.

**Chưa có**

- Lịch sao lưu tự động.
- Bản sao ở máy khác. Hỏng máy là mất cả database lẫn backup.

**Đề xuất**

1. Sao lưu `pl_moc` trước mỗi lần gộp nhánh hoặc dựng lại.
2. Sao lưu tự động mỗi đêm, chép một bản sang nơi khác, mã hóa.
3. Thử khôi phục mỗi tháng và ghi lại thời gian.

TODO: cần bổ sung - mức mất dữ liệu tối đa công ty chấp nhận.
