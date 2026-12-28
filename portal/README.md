# Portal khách hàng

Web riêng cho khách của NPP Phan Lâm (minimart, khách sạn, quán ăn…): xem đơn hàng và trạng thái giao, lô và hạn dùng đã
giao, công nợ và hóa đơn PDF, đặt hàng. Dữ liệu lấy từ Odoo qua JSON-RPC; portal không có database riêng.

- `portal/backend`: NestJS + TypeScript. Mọi API nằm dưới `/api`. Production: Nest phục vụ luôn bản build của frontend.
- `portal/frontend`: React + Vite + TypeScript, React Router, TanStack Query.

Đặt hàng trên portal chỉ tạo **báo giá** (sale.order nháp, `origin = Portal`). NVKD xác nhận trong Odoo như mọi đơn khác,
nên kiểm hạn mức nợ, FEFO (`pl_fefo_pick`) và lập tuyến (`pl_delivery_route`) giữ nguyên luồng hiện có. Portal không bao
giờ gọi `action_confirm`.

## Chạy dev

Cần Odoo đang chạy (`docker compose up -d`) và Node.js 22 trở lên. Lần đầu:

```bash
python scripts/setup_portal.py
```

Script tạo user kỹ thuật `portal_api` trong Odoo, ghi `ODOO_USER`, `ODOO_PASSWORD`, `JWT_SECRET` vào `portal/backend/.env`
(không commit). Sau đó cài thư viện một lần: `npm install` trong `portal/backend` và `portal/frontend`.

Hai lệnh, mỗi lệnh một terminal:

```bash
npm --prefix portal/backend run start:dev
```

```bash
npm --prefix portal/frontend run dev
```

Mở http://localhost:5173. Vite chuyển `/api` sang Nest ở cổng 3000, nên cookie đăng nhập cùng origin.

Kiểm tra trước khi commit: `npm run lint`, `npm run build` trong cả hai thư mục, `npm test` trong `portal/backend`.

## Chạy bằng Docker

```bash
docker compose up -d --build portal
```

Image build nhiều tầng (`portal/Dockerfile`): build web, build API, image chạy chỉ có Nest. Container đọc
`portal/backend/.env`, riêng `ODOO_URL` được đặt thành `http://odoo:8069` (cùng network với Odoo). Portal nghe ở
http://127.0.0.1:3000 (đổi bằng `PORTAL_HTTP_PORT` trong `.env` gốc). Ra Internet thì đặt sau Caddy/HTTPS, đặt
`COOKIE_SECURE=true` và `TRUST_PROXY=1` trong `portal/backend/.env`.

## Biến môi trường (`portal/backend/.env`)

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `PORT` | 3000 | Cổng HTTP của Nest |
| `ODOO_URL` | | URL Odoo. Dev: `http://localhost:8069`; trong compose tự đặt `http://odoo:8069` |
| `ODOO_DB` | | Database Odoo, vd `pl_moc` |
| `ODOO_USER`, `ODOO_PASSWORD` | | User nội bộ kỹ thuật (`portal_api`), chỉ nằm trong `.env` |
| `ODOO_TIMEOUT_MS` | 30000 | Timeout mỗi lần gọi Odoo |
| `JWT_SECRET` | | Khóa ký JWT, ít nhất 32 ký tự |
| `JWT_TTL_HOURS` | 12 | Thời hạn phiên đăng nhập (JWT và cookie) |
| `COOKIE_SECURE` | false | `true` khi chạy sau HTTPS |
| `LOGIN_RATE_LIMIT`, `LOGIN_RATE_TTL_SECONDS` | 5, 60 | Số lần thử đăng nhập mỗi IP trong khoảng thời gian |
| `TRUST_PROXY` | 0 | Số proxy tin cậy phía trước, để giới hạn đăng nhập theo đúng IP khách |
| `SESSION_RECHECK_SECONDS` | 60 | Bao lâu backend hỏi lại Odoo xem tài khoản còn quyền portal không |
| `ORDER_CUTOFF` | 17:00 | Giờ chốt đơn: đặt trước giờ này giao ngày mai, từ giờ này trở đi giao ngày kia |
| `ORDER_TIMEZONE` | Asia/Ho_Chi_Minh | Múi giờ tính giờ chốt, ngày giao, ngày quá hạn |
| `DELIVERY_HOUR` | 8 | Giờ ghi vào `commitment_date` của đơn |
| `DEFAULT_SALESPERSON_LOGIN` | admin | NVKD nhận đơn khi khách chưa có Salesperson; để trống thì đơn không gán NVKD |
| `WEB_DIST` | | Thư mục build của web để Nest phục vụ (Docker đặt `/app/public`); dev để trống |

`.env.example` còn có khối `PORTAL_DEMO_*`: mã khách và login của 3 khách demo, dùng cho `scripts/check_portal.py`. Mật khẩu
trong file này chỉ là placeholder; mật khẩu test do `scripts/portal_spike.py` tạo nằm trong `portal/backend/.env`, ngoài Git.

## Cấp tài khoản portal cho khách

Trong Odoo:

1. Khách hàng (Contacts) phải có **Email**: email là tên đăng nhập. Nên đặt **Salesperson** (tab Sales & Purchase) để
   đơn từ portal giao cho đúng NVKD; không có thì dùng `DEFAULT_SALESPERSON_LOGIN`.
2. Mở khách hàng > biểu tượng bánh răng (Action) > **Grant portal access**, tích dòng khách hoặc người liên hệ, bấm
   **Grant Access**. Odoo gửi email mời đặt mật khẩu (cần mail server), hoặc quản trị đặt mật khẩu trong
   Settings > Users > (user portal) > Action > Change Password.
3. Thu hồi: cùng màn hình, **Revoke Access**.

Có thể cấp cho từng người liên hệ của công ty: portal luôn quy về công ty (commercial partner), nên mọi người liên hệ
của một khách thấy cùng đơn và công nợ. Chỉ user portal đăng nhập được; user nội bộ (nhân viên) bị từ chối.

## API

Mọi route trừ `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/health` cần cookie phiên (`pl_portal`,
httpOnly, SameSite=Lax). Chưa đăng nhập: 401. Id thuộc khách khác: 404. Backend kiểm lại với Odoo mỗi
`SESSION_RECHECK_SECONDS` (mặc định 60 giây) rằng user còn active, còn là user portal và vẫn thuộc đúng khách, nên
Revoke portal hay lưu trữ user trong Odoo có hiệu lực trong khoảng đó, không phải đợi phiên hết hạn.

| Method | Đường dẫn | Mô tả |
|---|---|---|
| POST | `/api/auth/login` | `{login, password}`: xác thực bằng user portal của khách, đặt cookie. Giới hạn số lần thử |
| POST | `/api/auth/logout` | Xóa cookie |
| GET | `/api/auth/me` | Thông tin khách đang đăng nhập |
| POST | `/api/auth/password` | `{currentPassword, newPassword}`: đổi mật khẩu (tối thiểu 10 ký tự, bằng mức của Odoo trong `scripts/setup_security.py`). Các phiên khác của user bị đăng xuất. Chung giới hạn số lần thử với đăng nhập |
| GET | `/api/orders?page=&limit=` | Đơn của khách, kèm trạng thái |
| GET | `/api/orders/:id` | Chi tiết: dòng hàng, lô và hạn dùng đã giao, phiếu giao, trạng thái và chuyến giao |
| POST | `/api/orders` | `{lines: [{productId, quantity}], note?}`: tạo báo giá chờ NVKD duyệt |
| PUT | `/api/orders/:id` | Cùng body: thay dòng hàng của đơn còn sửa được (`editable`: báo giá nháp đặt từ portal). Đơn đã xử lý → 409 |
| POST | `/api/orders/:id/cancel` | Hủy đơn còn sửa được, đóng việc "Duyệt đơn từ portal" của NVKD. Đơn đã xử lý → 409 |
| GET | `/api/orders/:id/reorder` | Dòng hàng của một đơn cũ để bỏ lại vào giỏ (giá hiện hành; hàng không còn bán thì bỏ qua) |
| GET | `/api/orders/delivery-window` | Giờ chốt kế tiếp và ngày giao nếu đặt ngay bây giờ (cùng quy tắc khi tạo đơn) |
| GET | `/api/products?q=&category=&page=&limit=` | Sản phẩm bán được, kèm danh mục, ảnh, tình trạng tồn (`stock`: còn hàng / còn ít kèm số lượng / hết) và bậc giá sỉ theo bảng giá của khách |
| GET | `/api/products/categories` | Danh mục có hàng đang bán, kèm số sản phẩm |
| GET | `/api/products/frequent` | Hàng khách hay đặt trong 180 ngày: số đơn, số lượng và ngày đặt gần nhất |
| GET | `/api/products/:id/image` | Ảnh 256px của sản phẩm đang bán (404 nếu Odoo chưa có ảnh) |
| GET | `/api/invoices?status=all\|unpaid&page=&limit=` | Hóa đơn và phiếu trả hàng đã post |
| GET | `/api/debt-summary` | Tổng nợ, nợ quá hạn, số hóa đơn chưa trả, số ngày quá hạn lâu nhất |
| GET | `/api/invoices/:id/pdf` | PDF hóa đơn |
| GET | `/api/health` | Kiểm tra sống |

Trạng thái đơn: **Chờ duyệt** (báo giá) → **Đã xác nhận** → **Đang soạn hàng** (phiếu xuất đã giữ hàng, kể cả khi đã
được xếp chuyến mà kho chưa soạn xong) → **Đang giao** (phiếu nằm trong chuyến của kế hoạch giao hàng đã xác nhận và đã
soạn xong: xe, "điểm X/Y", ngày giao) → **Đã giao** / **Giao thiếu** (có dòng giao chưa đủ, hoặc còn backorder chờ giao).
Portal không trả link Google Maps của tuyến hay thông tin nào của các điểm giao khác.

- **Soạn xong** là *Picking Status* = *Picked* hoặc *Picked Short* (`pl_pick_state`, module `pl_scan_mobile`), do trang
  `/scan` hoặc nút *Finish Picking* ghi. Phiếu soạn ngoài `/scan` không có trạng thái này nên khách thấy "Đang soạn hàng"
  cho tới khi điều phối *Validate*, rồi chuyển thẳng sang "Đã giao".
- **Chờ giao lại**: lần giao trước không thành công, kèm ngày giao mới, cho tới khi phiếu đi chuyến mới.
- **Đã giao, có trả hàng**: đã giao đủ rồi khách trả lại (phiếu trả đã Done). Giao chưa đủ mà khách còn trả thì vẫn là
  "Giao thiếu", kèm ghi chú có hàng trả. Từng dòng ghi riêng số đã giao và số trả lại. Hàng đổi (nút *Exchange*) được Odoo
  tính như một lần giao thêm, nên đơn giao thiếu mà có đổi hàng thì số đã giao gồm cả hàng đổi.

Giờ đặt (`dateOrder`) và thứ tự danh sách: đơn đặt từ portal lấy lúc khách gửi đơn (`create_date`), vì Odoo ghi đè
`date_order` khi nhân viên xác nhận. Đơn nhân viên nhập hoặc nhập từ dữ liệu cũ lấy `date_order`.

## Bảo mật

- Khách đăng nhập bằng user portal của chính họ (`common.authenticate`). JWT chỉ chứa uid và commercial partner id.
- Dữ liệu đọc bằng user kỹ thuật, nên mọi truy vấn trong service đều ép domain theo commercial partner lấy từ JWT
  (`@CurrentPartner()`); API không nhận partner/khách hàng từ client. `ValidationPipe` toàn cục với `whitelist` và
  `forbidNonWhitelisted`: field lạ hoặc sai kiểu trả 400.
- Lỗi Odoo không trả traceback ra client: lỗi nghiệp vụ (UserError) thành 400, còn lại 502 và ghi log phía server.
- Giao diện không lưu token trong localStorage; giỏ hàng nằm trong sessionStorage, không chứa thông tin đăng nhập.

## Kiểm tra trên Odoo

`scripts/check_portal.py` nhân bản `pl_moc`, chạy API thật trỏ vào bản nhân bản và kiểm: đăng nhập, 401, chặn chéo
khách (404), đặt hàng (nháp, origin, NVKD, giá, ngày giao theo giờ chốt, body sai → 400), xác nhận và giao trong Odoo
rồi đối chiếu lô/hạn dùng và trạng thái từng bước (lập tuyến, soạn, giao không thành công, giao lại), giờ đặt và thứ tự
danh sách sau khi nhân viên xác nhận, trả hàng và giao thiếu, tổng công nợ. Xem docstring của script.
