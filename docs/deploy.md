# CI/CD: kiểm tra PR và deploy lên VPS (Azure VM)

Repository có hai workflow GitHub Actions:

| Workflow | Chạy khi | Làm gì |
|---|---|---|
| [`CI`](../.github/workflows/ci.yml) | mọi PR, push lên `main`, chạy tay | biên dịch Python, kiểm tra `__manifest__.py`, chạy unit test thuần Python trong `custom_addons/*/tests`, validate Compose, rồi dựng Odoo 18 + PostgreSQL 15 thật, cài toàn bộ module nhóm vào database trống và chạy update lần hai; lint, test, build portal |
| [`Deploy`](../.github/workflows/deploy.yml) | `CI` xanh trên `main`, hoặc chạy tay trên `main` | merge vào `main` là tự deploy: SSH vào server, checkout đúng commit vừa qua CI, chạy [`scripts/deploy.sh`](../scripts/deploy.sh) |

`Deploy` chỉ chạy khi repository variable `DEPLOY_ENABLED` là `true`. Biến này đã bật từ 26/12/2026: **merge vào `main` là lên web thật**, Odoo ngừng khoảng nửa phút. Muốn tạm dừng thì đổi thành `false`.

Đang chạy: https://erp.phanlam.id.vn (Odoo, trang quét ở `/scan`) và https://portal.phanlam.id.vn (portal).

## CI

Bước cài module dùng đúng image đã pin trong `.env.example` và submodule OCA đã khóa commit, với `.env` và `config/odoo.conf` sinh mật khẩu ngẫu nhiên trong lúc chạy. Odoo không phải lúc nào cũng trả mã lỗi khi cài hỏng, nên CI đọc thêm log và fail nếu có dòng `ERROR` hoặc `CRITICAL`. Khi fail, log được đính kèm vào lần chạy (artifact `odoo-logs`).

Module mới trong `custom_addons/` được CI tự nhận nếu có `__manifest__.py` và không đặt `installable: False`. Unit test thuần Python đặt trong `custom_addons/<module>/tests/`, không có `tests/__init__.py`, như `pl_delivery_route` và `pl_fefo_pick`.

Chạy các bước nhẹ trên máy trước khi push:

~~~bash
python3 scripts/ci/check_manifests.py
python3 -m unittest discover -s custom_addons/pl_fefo_pick/tests -v
~~~

Nên bật branch protection cho `main` trên GitHub (Settings → Branches), yêu cầu ba check `Syntax, manifests, unit tests`, `Portal lint, tests, build` và `Install modules on Odoo 18` xanh trước khi merge.

## Tạo máy trên Azure

Dùng **một Azure VM**, không dùng App Service hay Container Apps: `docker-compose.yml` gắn code từ thư mục trên máy, và Odoo cần ổ đĩa giữ filestore. Chạy trong Azure Cloud Shell (Bash) hoặc máy đã cài Azure CLI:

~~~bash
az group create --name phanlam-erp --location southeastasia
~~~

~~~bash
az vm create --resource-group phanlam-erp --name erp --image Ubuntu2404 \
  --size Standard_B2als_v2 --os-disk-size-gb 64 --storage-sku StandardSSD_LRS \
  --admin-username azureuser --ssh-key-values "<nội dung ~/.ssh/id_ed25519.pub>" \
  --public-ip-sku Standard
~~~

Lúc này máy chỉ mở cổng 22. Chỉ mở 80 và 443 **sau khi đã khôi phục database và đổi mật khẩu** (bước 7 bên dưới):

~~~bash
az vm open-port --resource-group phanlam-erp --name erp --port 80,443 --priority 900
~~~

- `Standard_B2als_v2` có 2 vCPU, 4 GB RAM. Máy 2 GB dễ thiếu bộ nhớ khi build portal. Giá niêm yết ở Southeast Asia tra ngày 26/12/2026 là 0,0472 USD/giờ, khoảng 34 USD/tháng nếu chạy liên tục, chưa gồm ổ đĩa và IP. Subscription sinh viên có thể không mở mọi region hoặc size; khi `az vm create` báo không được phép thì đổi `--location` hoặc `--size` (server hiện tại ở `malaysiawest`).
- IP loại Standard là IP tĩnh, tắt mở máy không đổi.
- Cổng 22 mở cho mọi IP vì runner của GitHub không có IP cố định; máy chỉ nhận SSH key, không nhận mật khẩu.
- Tắt máy để ngừng tính tiền CPU: `az vm deallocate --resource-group phanlam-erp --name erp` (tắt từ trong máy thì vẫn bị tính). Trong lúc máy tắt, Deploy sẽ báo đỏ.

Cần **một tên miền với hai tên con** cùng trỏ bản ghi A về IP của máy: một cho Odoo, một cho portal. Tên miễn phí `<nhãn>.southeastasia.cloudapp.azure.com` chỉ có một cho mỗi IP, và dùng chung giới hạn cấp chứng chỉ Let's Encrypt với mọi khách Azure vì không nằm trong Public Suffix List.

## Chuẩn bị server (làm một lần)

Các bước dưới đây đúng cho mọi server Ubuntu 24.04, không riêng Azure. Đăng nhập Azure VM lần đầu bằng `ssh azureuser@<ip-server>`.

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
   PORTAL_DOMAIN=dathang.ten-mien-cua-nhom.vn
   ODOO_DB=pl_moc
   ~~~

   `COMPOSE_FILE` làm mọi lệnh `docker compose` trên server (kể cả `scripts/backup.sh`) dùng thêm [`docker-compose.prod.yml`](../docker-compose.prod.yml): service `caddy` chạy luôn, mở 80/443 và tự lấy chứng chỉ Let's Encrypt cho `DOMAIN` và `PORTAL_DOMAIN` theo [`caddy/Caddyfile.prod`](../caddy/Caddyfile.prod). Odoo và portal vẫn chỉ nghe ở `127.0.0.1`.

5. Sửa `config/odoo.conf`: đặt `admin_passwd` mạnh, thêm `list_db = False` và `dbfilter = ^pl_moc$` (đúng `ODOO_DB`). Giữ `proxy_mode = True` và `workers = 0`.

6. Chạy Odoo và tạo database. Chưa chạy `deploy.sh` ở bước này: nó bật Caddy, mà cổng 80/443 còn đóng thì xin chứng chỉ sẽ thất bại.

   ~~~bash
   docker compose up -d db odoo
   ~~~

   Trang quản lý database bị Caddy chặn từ Internet. Tạo database qua SSH tunnel từ máy mình: `ssh -L 8069:127.0.0.1:8069 deploy@<ip-server>`, mở http://localhost:8069/web/database/manager, tạo database tên đúng `ODOO_DB` (`list_db = False` cũng chặn trang này, phải tạm bỏ dòng đó và khởi động lại Odoo), rồi cài các module nhóm trong Apps. Cũng qua tunnel này để chạy `scripts/seed_import.py` hoặc khôi phục một bản backup bằng `scripts/restore.sh`.

   Đưa dữ liệu từ máy mình lên thì nhanh hơn: chép thư mục `backups/<db>_<thời gian>` lên server bằng `scp -r`, rồi `scripts/restore.sh backups/<thư mục> pl_moc`. Bản backup mang theo cả tài khoản và mật khẩu cũ: qua tunnel, đổi mật khẩu `admin` và các tài khoản demo **trước khi** mở cổng 80/443. Tắt luôn tự đăng ký: Settings > Customer Account > *On invitation*.

7. Mở cổng 80, 443, rồi bật portal, chạy trên server (hỏi mật khẩu `admin` của Odoo, tạo `portal/backend/.env`):

   ~~~bash
   python3 scripts/setup_portal.py --db pl_moc
   ~~~

   ~~~bash
   scripts/deploy.sh
   ~~~

   Chưa có `portal/backend/.env` thì `deploy.sh` bỏ qua portal và báo trong log. `COOKIE_SECURE` và `TRUST_PROXY` do `docker-compose.prod.yml` đặt sẵn.

   Sau đó đăng nhập `admin` một lần qua tên miền thật, để Odoo cập nhật `web.base.url` (đã vào qua tunnel thì nó đang là `localhost`).

## Bật Deploy trên GitHub

Tạo SSH key riêng cho GitHub Actions trên máy mình (không dùng key cá nhân):

~~~bash
ssh-keygen -t ed25519 -N "" -C "github-actions-deploy" -f deploy_key
~~~

Thêm nội dung `deploy_key.pub` vào `~deploy/.ssh/authorized_keys` trên server. Lấy host key của server (chạy từ máy tin cậy, so khớp fingerprint với `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` trên server):

~~~bash
ssh-keyscan -t ed25519 <ip-server>
~~~

Trên GitHub, Settings → Environments, tạo environment `production` (nên giới hạn deployment branch là `main`, và thêm required reviewer nếu muốn duyệt tay từng lần deploy). Tạo environment và required reviewer cần quyền chủ repo. Chỉ có quyền Write thì đặt các giá trị dưới đây ở mức repository, workflow vẫn đọc được:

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
3. Build lại portal, khởi động lại mọi service, đợi `/web/health` của Odoo và `/api/health` của portal, mỗi cái tối đa 120 giây.

Nếu update module lỗi, script để Odoo dừng (không chạy code mới trên database update dở), in đường dẫn bản backup vừa tạo và thoát với mã lỗi, workflow báo đỏ. Khôi phục theo đúng thứ tự: `git checkout --detach <commit cũ>`, `docker compose up -d odoo` (`restore.sh` cần Odoo đang chạy), `scripts/restore.sh <thư mục backup> <ODOO_DB>`, `scripts/deploy.sh`. Script chỉ update module đã cài; module mới thêm vào `custom_addons/` phải cài lần đầu trong Apps.

Deploy tay (khi GitHub Actions lỗi, hoặc muốn quay về commit cũ):

~~~bash
cd ~/erp
git fetch --prune origin
git checkout --detach origin/main   # hoặc một commit cụ thể
scripts/deploy.sh
~~~

Server checkout ở trạng thái detached HEAD và không được sửa file đã track trong repository; `git checkout` sẽ dừng nếu có thay đổi local. Chỉ `.env`, `config/odoo.conf`, `portal/backend/.env` và `backups/` là riêng của server.

## Giới hạn

- Tính tới 26/12/2026, `CI` đã chạy thật trên GitHub và xanh trên `main` (lần gần nhất 26/12/2026). Workflow `Deploy` chạy thật lần đầu cùng ngày, bấm chạy tay, thành công.
- CI chỉ kiểm tra cài và update module, chưa chạy test Odoo (`--test-enable`) hay các script `scripts/check_*.py`, vì các script đó cần dữ liệu `pl_moc`.
- Không có môi trường staging; mọi commit qua CI trên `main` đi thẳng lên production. Thêm required reviewer cho environment `production` nếu muốn duyệt trước.
- Rollback chưa tự động.
- Backup nằm cùng ổ đĩa với server. Mất máy là mất cả backup, nên thỉnh thoảng chép `backups/` về máy khác.
