# CI/CD: kiểm tra PR và deploy lên VPS

Repository có hai workflow GitHub Actions:

| Workflow | Chạy khi | Làm gì |
|---|---|---|
| [`CI`](../.github/workflows/ci.yml) | mọi PR, push lên `main`, chạy tay | biên dịch Python, kiểm tra `__manifest__.py`, chạy unit test thuần Python trong `custom_addons/*/tests`, validate Compose, rồi dựng Odoo 18 + PostgreSQL 15 thật, cài toàn bộ module nhóm vào database trống và chạy update lần hai |
| [`Deploy`](../.github/workflows/deploy.yml) | `CI` xanh trên `main`, hoặc chạy tay trên `main` | SSH vào VPS, checkout đúng commit vừa qua CI, chạy [`scripts/deploy.sh`](../scripts/deploy.sh) |

`Deploy` tắt cho tới khi đặt repository variable `DEPLOY_ENABLED=true`, nên trước khi có server chỉ CI chạy.

## CI

Bước cài module dùng đúng image đã pin trong `.env.example` và submodule OCA đã khóa commit, với `.env` và `config/odoo.conf` sinh mật khẩu ngẫu nhiên trong lúc chạy. Odoo không phải lúc nào cũng trả mã lỗi khi cài hỏng, nên CI đọc thêm log và fail nếu có dòng `ERROR` hoặc `CRITICAL`. Khi fail, log được đính kèm vào lần chạy (artifact `odoo-logs`).

Module mới trong `custom_addons/` được CI tự nhận nếu có `__manifest__.py` và không đặt `installable: False`. Unit test thuần Python đặt trong `custom_addons/<module>/tests/`, không có `tests/__init__.py`, như `pl_delivery_route` và `pl_fefo_pick`.

Chạy các bước nhẹ trên máy trước khi push:

~~~bash
python3 scripts/ci/check_manifests.py
python3 -m unittest discover -s custom_addons/pl_fefo_pick/tests -v
~~~

Nên bật branch protection cho `main` trên GitHub (Settings → Branches), yêu cầu hai check `Syntax, manifests, unit tests` và `Install modules on Odoo 18` xanh trước khi merge.

## Chuẩn bị VPS (làm một lần)

Cần một server Linux (Ubuntu 24.04, tối thiểu 2 GB RAM), một tên miền trỏ bản ghi A về IP server, cổng 22, 80, 443 mở.

1. Cài Docker Engine và plugin Compose theo hướng dẫn chính thức của Docker, cài `git`, `curl`, `python3`.
2. Tạo user deploy có quyền chạy Docker:

   ~~~bash
   sudo adduser --disabled-password deploy
   sudo usermod -aG docker deploy
   ~~~

3. Đăng nhập bằng user `deploy`, clone repository và tạo file cấu hình:

   ~~~bash
   git clone --recurse-submodules https://github.com/Paulhoang8326/IS336-R11-G10-ERP.git ~/erp
   cd ~/erp
   cp .env.example .env
   cp config/odoo.example.conf config/odoo.conf
   ~~~

   Nếu repository private, thêm một deploy key chỉ đọc (Settings → Deploy keys) và clone bằng địa chỉ SSH.

4. Sửa `.env`: đặt `POSTGRES_PASSWORD` mạnh, bỏ comment và điền:

   ~~~text
   COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml
   DOMAIN=erp.ten-mien-cua-nhom.vn
   ODOO_DB=pl_moc
   ~~~

   `COMPOSE_FILE` làm mọi lệnh `docker compose` trên server (kể cả `scripts/backup.sh`) dùng thêm [`docker-compose.prod.yml`](../docker-compose.prod.yml): service `caddy` chạy luôn, mở 80/443 và tự lấy chứng chỉ Let's Encrypt cho `DOMAIN` theo [`caddy/Caddyfile.prod`](../caddy/Caddyfile.prod). Odoo vẫn chỉ nghe ở `127.0.0.1:8069`.

5. Sửa `config/odoo.conf`: đặt `admin_passwd` mạnh, thêm `list_db = False` và `dbfilter = ^pl_moc$` (đúng `ODOO_DB`). Giữ `proxy_mode = True` và `workers = 0`.

6. Chạy lần đầu và tạo database:

   ~~~bash
   docker compose up -d
   ~~~

   Trang quản lý database bị Caddy chặn từ Internet. Tạo database qua SSH tunnel từ máy mình: `ssh -L 8069:127.0.0.1:8069 deploy@<ip-server>`, mở http://localhost:8069/web/database/manager, tạo database tên đúng `ODOO_DB`, rồi cài các module nhóm trong Apps. Cũng qua tunnel này để chạy `scripts/seed_import.py` hoặc khôi phục một bản backup bằng `scripts/restore.sh`.

## Bật Deploy trên GitHub

Tạo SSH key riêng cho GitHub Actions trên máy mình (không dùng key cá nhân):

~~~bash
ssh-keygen -t ed25519 -N "" -C "github-actions-deploy" -f deploy_key
~~~

Thêm nội dung `deploy_key.pub` vào `~deploy/.ssh/authorized_keys` trên server. Lấy host key của server (chạy từ máy tin cậy, so khớp fingerprint với `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` trên server):

~~~bash
ssh-keyscan -t ed25519 <ip-server>
~~~

Trên GitHub, Settings → Environments, tạo environment `production` (nên giới hạn deployment branch là `main`, và thêm required reviewer nếu muốn duyệt tay từng lần deploy). Trong environment đó thêm:

| Loại | Tên | Giá trị |
|---|---|---|
| Secret | `DEPLOY_HOST` | IP hoặc tên server |
| Secret | `DEPLOY_USER` | `deploy` |
| Secret | `DEPLOY_PORT` | cổng SSH, bỏ trống nếu là 22 |
| Secret | `DEPLOY_SSH_KEY` | toàn bộ nội dung file `deploy_key` |
| Secret | `DEPLOY_KNOWN_HOSTS` | dòng `ssh-keyscan` in ra |
| Variable | `DEPLOY_PATH` | `/home/deploy/erp` |
| Variable | `DEPLOY_URL` | `https://erp.ten-mien-cua-nhom.vn` |

Cuối cùng, Settings → Secrets and variables → Actions → Variables, thêm repository variable `DEPLOY_ENABLED` = `true`. Xóa file `deploy_key` trên máy sau khi đã dán vào GitHub.

## Một lần deploy làm gì

[`scripts/deploy.sh`](../scripts/deploy.sh) chạy trên server, sau khi workflow đã `git fetch` và `git checkout --detach <commit>`:

1. Cập nhật submodule OCA theo commit đã khóa, pull image.
2. Nếu database `ODOO_DB` đã có: backup database kèm filestore bằng `scripts/backup.sh`, chỉ giữ `BACKUP_KEEP` bản mới nhất (mặc định 14); dừng Odoo, chạy `odoo -u <các module nhóm> --stop-after-init`.
3. Khởi động lại mọi service, đợi `/web/health` trả về OK trong 120 giây.

Nếu update module lỗi, script để Odoo dừng (không chạy code mới trên database update dở), in đường dẫn bản backup vừa tạo và thoát với mã lỗi, workflow báo đỏ. Khôi phục bằng `scripts/restore.sh <thư mục backup> <ODOO_DB>`, checkout lại commit cũ rồi chạy lại `scripts/deploy.sh`. Script chỉ update module đã cài; module mới thêm vào `custom_addons/` phải cài lần đầu trong Apps.

Deploy tay (khi GitHub Actions lỗi, hoặc muốn quay về commit cũ):

~~~bash
cd ~/erp
git fetch --prune origin
git checkout --detach origin/main   # hoặc một commit cụ thể
scripts/deploy.sh
~~~

Server checkout ở trạng thái detached HEAD và không được sửa file đã track trong repository; `git checkout` sẽ dừng nếu có thay đổi local. Chỉ `.env`, `config/odoo.conf` và `backups/` là riêng của server.

## Giới hạn

- Tính tới 25/12/2026, `CI` đã chạy thật trên GitHub và xanh trên `main` (lần gần nhất 08/12/2026). `Deploy` chưa chạy lần nào: mọi lần đều *skipped* vì chưa đặt `DEPLOY_ENABLED`, và nhóm chưa có VPS. Lần đầu bật cần theo dõi log ở tab Actions.
- CI chỉ kiểm tra cài và update module, chưa chạy test Odoo (`--test-enable`) hay các script `scripts/check_*.py`, vì các script đó cần dữ liệu `pl_moc`.
- Không có môi trường staging; mọi commit qua CI trên `main` đi thẳng lên production. Thêm required reviewer cho environment `production` nếu muốn duyệt trước.
- Rollback chưa tự động.
