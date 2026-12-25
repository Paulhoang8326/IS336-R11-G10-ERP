# IS336-R11-G10-ERP

Đồ án **IS336 – Hoạch định nguồn lực doanh nghiệp**, lớp **IS336.R11**, **nhóm 10**, UIT. Môi trường phát triển chạy **Odoo 18 Community official image** và **PostgreSQL 15** bằng Docker Compose. Repository: https://github.com/Paulhoang8326/IS336-R11-G10-ERP.

## Bắt đầu trên Windows

Cài Docker Desktop và bật Linux Docker Engine. Chỉ cần clone repository nhóm; không cần clone source Odoo riêng để chạy Docker.

~~~powershell
git clone --recurse-submodules https://github.com/Paulhoang8326/IS336-R11-G10-ERP.git
cd IS336-R11-G10-ERP
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
if (-not (Test-Path config/odoo.conf)) { Copy-Item config/odoo.example.conf config/odoo.conf }
~~~

Đặt `POSTGRES_PASSWORD` mạnh trong `.env` và thay `REPLACE_WITH_LOCAL_MASTER_PASSWORD` bằng mật khẩu master mạnh trong `config/odoo.conf`. Hai file local bị Git ignore và không tự cập nhật khi pull; nếu đã tạo từ trước, xem [setup.md](docs/setup.md) để sửa hai dòng image và dòng `addons_path`. Không commit hoặc chia sẻ mật khẩu. Trên máy khởi tạo, hai file đã được tạo với mật khẩu ngẫu nhiên riêng.

~~~powershell
docker compose config --quiet
docker compose pull
docker compose up -d
docker compose ps
~~~

Khi `db` healthy và `odoo` running, truy cập http://localhost:8069/. Để xem lỗi: `docker compose logs --tail=100 db odoo`. Việc tạo database Odoo, tài khoản ứng dụng và cài module chỉ thực hiện sau này khi nhóm cần.

## Cấu trúc

~~~text
IS336-R11-G10-ERP/
├── .github/workflows/           # CI cho mọi PR, deploy lên VPS khi main xanh, xem docs/deploy.md
├── docker-compose.yml           # thêm service caddy (profile phone) để quét bằng điện thoại
├── docker-compose.prod.yml      # bổ sung cho server production: Caddy HTTPS công khai
├── caddy/Caddyfile              # HTTPS trong mạng Wi-Fi cho điện thoại, xem docs/barcode.md
├── caddy/Caddyfile.prod         # HTTPS Let's Encrypt cho server production
├── .env.example
├── .env                         # local, ignored
├── .gitmodules                  # khai báo 7 submodule OCA
├── config/
│   ├── odoo.example.conf
│   └── odoo.conf                # local, ignored
├── portal/                      # website cho khách đặt hàng, xem đơn, công nợ (NestJS + React), xem portal/README.md
├── custom_addons/               # module nhóm, bind mount read-only
│   ├── pl_base/                 # module nền Phan Lam Base
│   ├── pl_barcode_camera/       # quét mã vạch bằng camera trong app Barcodes
│   ├── pl_credit_hold/          # giữ đơn bán chờ Quản lý bán hàng duyệt khi vượt hạn mức hoặc có nợ quá hạn
│   ├── pl_delivery_route/       # kế hoạch giao hàng: xếp phiếu xuất lên xe, sắp tuyến, Maps, lô phiếu, phiếu xếp hàng
│   ├── pl_fefo_pick/            # giữ hàng cho đơn bán chỉ từ lô còn đủ hạn dùng tối thiểu của khách
│   ├── pl_product_barcode/      # nút Generate Barcode sinh EAN-13 nội bộ
│   ├── pl_purchase_replenish/   # NV mua hàng (Purchase / User) dùng màn hình Replenishment, tạo RFQ từ quy tắc Min/Max
│   └── pl_scan_mobile/          # trang quét /scan cho điện thoại: nhận hàng, soạn hàng, kiểm kê
├── oca/                         # submodule OCA nhánh 18.0, bind mount read-only
│   ├── account-financial-reporting/
│   ├── reporting-engine/
│   ├── server-tools/
│   ├── server-ux/
│   ├── stock-logistics-barcode/
│   ├── stock-logistics-workflow/
│   └── web/
├── scripts/
│   ├── deploy.sh                # deploy trên server: backup, update module, kiểm tra health
│   ├── ci/                      # kiểm tra manifest, liệt kê module cho CI và deploy
│   ├── backup.sh                # backup/restore database kèm filestore
│   ├── backup.ps1
│   ├── restore.sh
│   ├── restore.ps1
│   ├── gen_seed.py              # sinh bộ dữ liệu demo từ seed/danh_muc/
│   ├── seed_import.py           # nạp bộ demo vào Odoo qua XML-RPC
│   ├── setup_warehouse.py       # cấu hình kho, chạy sau seed_import.py
│   ├── setup_barcode.py         # cấu hình quét mã vạch: ô → sản phẩm → lô, chặn quét nhầm lô; tài khoản máy quét
│   ├── setup_purchase.py        # bật duyệt mọi đơn mua, tài khoản Giám đốc và NV mua hàng
│   ├── setup_portal.py          # tạo tài khoản kỹ thuật portal_api, ghi portal/backend/.env
│   ├── setup_sales.py           # cấu hình tài khoản bán hàng (ql_ban_hang, nv_kinh_doanh) cho luồng duyệt công nợ
│   ├── rebuild_main_db.py       # dựng lại pl_moc từ seed hiện tại, giữ bản cũ và backup
│   ├── check_credit_hold.py     # chạy thử pl_credit_hold (7 case duyệt công nợ) trên bản nhân bản của pl_moc
│   ├── check_route.py           # chạy thử pl_delivery_route trên bản nhân bản của pl_moc
│   ├── check_fefo.py            # chạy thử pl_fefo_pick trên bản nhân bản của pl_moc
│   ├── check_o2c.py             # chạy thử Order-to-Cash từ mua hàng đến thu tiền trên bản nhân bản của pl_moc
│   ├── check_p2p.py             # chạy thử Procure-to-Pay: nhận hàng, hóa đơn NCC, trả tiền, ngoại lệ, trên bản nhân bản của pl_moc
│   ├── check_po_approval.py     # chạy thử luồng Giám đốc duyệt đơn mua trên bản nhân bản của pl_moc
│   ├── check_reorder.py         # chạy thử quy tắc Min/Max và RFQ từ Replenishment trên bản nhân bản của pl_moc
│   ├── check_portal.py          # chạy thử API của portal trên bản nhân bản của pl_moc
│   ├── portal_spike.py          # tạo khách demo có tài khoản portal
│   ├── check_barcode.py         # chạy thử quét nhập, xuất FEFO, kiểm kê trên bản nhân bản của pl_moc
│   ├── check_scan_mobile.py     # chạy thử trang quét /scan bằng tài khoản máy quét trên bản nhân bản của pl_moc
│   └── seminar3/                # database và kịch bản kiểm tra cho seminar 03
├── seed/
│   ├── danh_muc/                # danh mục sản phẩm, nhà cung cấp (đầu vào)
│   └── demo/                    # bộ demo do gen_seed.py sinh
├── backups/                     # tạo khi chạy backup, ignored
├── docs/
│   ├── docker_setup.md
│   ├── deploy.md                # CI/CD: GitHub Actions, chuẩn bị VPS, deploy và khôi phục
│   ├── setup.md
│   ├── contributing.md
│   ├── odoo_version.md
│   ├── barcode.md               # quét mã vạch: cấu hình, quét bằng iPhone, kiểm tra
│   ├── barcode_check.md         # Odoo Community quét được tới đâu, các phương án, kết quả giai đoạn 2
│   ├── seed.md                  # cách nạp dữ liệu demo vào Odoo
│   ├── seed_data.md             # bộ dữ liệu demo gồm gì, các file CSV
│   ├── credit_hold.md           # giữ đơn chờ duyệt công nợ: điều kiện, vai trò, luồng duyệt và kiểm tra
│   ├── delivery_route.md        # lập kế hoạch giao hàng: cài, dùng, thuật toán
│   ├── fefo_pick.md             # giữ hàng theo hạn dùng tối thiểu của khách
│   ├── o2c_check.md             # kiểm tra Order-to-Cash: các bước, kết quả, giới hạn
│   ├── p2p_check.md             # kiểm tra Procure-to-Pay: các bước, ngoại lệ mua hàng, kết quả, giới hạn
│   └── report/                  # nguồn nội dung cho báo cáo đồ án, bắt đầu từ 00_doi_chieu.md
└── README.md
~~~

Compose chỉ bind HTTP vào `127.0.0.1:8069` và dùng hai named volumes cho PostgreSQL và dữ liệu Odoo. `docker compose down` giữ volumes; không dùng `down -v` khi cần giữ dữ liệu. **Database tạo bằng Odoo 19 không mở được bằng Odoo 18, vì Odoo không hạ cấp database.** Ai đã tạo database thử bằng 19 thì xóa đi; nếu có dữ liệu cần giữ thì báo nhóm trước. Phát triển module Odoo 18 trong `custom_addons/`, không sửa Odoo core hay code trong `oca/`. Sao lưu database kèm filestore bằng `scripts/backup.sh <db>`, khôi phục bằng `scripts/restore.sh <thư mục backup> <db đích>`; trên Windows dùng bản `.ps1` cùng tham số. Xem [hướng dẫn Docker](docs/docker_setup.md), [quy tắc cộng tác](docs/contributing.md), [phiên bản image và OCA](docs/odoo_version.md), [quét mã vạch](docs/barcode.md), [nạp dữ liệu demo](docs/seed.md), [bộ dữ liệu demo](docs/seed_data.md), [lập kế hoạch giao hàng](docs/delivery_route.md), [giữ hàng theo hạn dùng tối thiểu](docs/fefo_pick.md), [kiểm tra Order-to-Cash](docs/o2c_check.md) và [kiểm tra Procure-to-Pay](docs/p2p_check.md). CI/CD và deploy lên VPS: [deploy.md](docs/deploy.md).
