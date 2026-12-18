# Phân quyền và bảo mật

## Bảo mật

`scripts/setup_security.py` cấu hình hai việc, chạy lại không đổi gì nếu đã đúng. `rebuild_main_db.py` gọi script này đầu bước 4 và kiểm lại ở bước 5.

~~~bash
python3 scripts/setup_security.py --db <database>
~~~

**Mật khẩu tối thiểu 10 ký tự.** Module `auth_password_policy` của Odoo, tham số `auth_password_policy.minlength` = 10 (*Settings > General Settings > Permissions > Minimum Password Length*). Odoo kiểm mỗi khi đặt hoặc đổi mật khẩu, qua giao diện hay XML-RPC. Mật khẩu đặt từ trước khi bật không bị kiểm lại, nên tài khoản cũ có mật khẩu ngắn vẫn đăng nhập được cho tới lần đổi sau. Vì vậy trong `rebuild_main_db.py` bước bảo mật chạy trước khi tạo tài khoản: biến `*_PASSWORD` trong `.env` ngắn hơn 10 ký tự thì bước 4 dừng.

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
