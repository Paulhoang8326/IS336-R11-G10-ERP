#!/usr/bin/env python3
"""Khôi phục database demo: xóa pl_demo rồi nhân bản pl_demo_clean thành pl_demo.

Dùng trước mỗi lần demo hoặc quay video. pl_demo_clean do scripts/make_demo_db.py tạo và không bị sửa.
Odoo tự ngắt các phiên đang mở pl_demo khi xóa; người demo đăng nhập lại sau khi reset.

    python scripts/reset_demo_db.py
    python scripts/reset_demo_db.py --db pl_demo_2 --clean pl_demo_clean

Mật khẩu master lấy từ ODOO_MASTER_PASSWORD, không có thì đọc admin_passwd trong config/odoo.conf.
"""

import argparse
import sys
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

from chung import URL, QuanLyDb  # noqa: E402
from make_demo_db import DB_CAM, DB_CLEAN, DB_DEMO  # noqa: E402


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--db", default=DB_DEMO)
    p.add_argument("--clean", default=DB_CLEAN)
    args = p.parse_args()
    if args.db == args.clean or args.db in DB_CAM:
        sys.exit(f"--db phải khác --clean và khác {sorted(DB_CAM)}")
    ql = QuanLyDb(args.url.rstrip("/"))
    if not ql.co(args.clean):
        sys.exit(f"Không có {args.clean}: chạy python scripts/make_demo_db.py trước")
    if ql.co(args.db):
        ql.xoa(args.db)
        print(f"Đã xóa {args.db}")
    ql.nhan_ban(args.clean, args.db)
    print(f"Đã khôi phục {args.db} từ {args.clean}")


if __name__ == "__main__":
    try:
        main()
    except xmlrpc.client.Fault as e:
        dong = [d for d in e.faultString.strip().splitlines() if d.strip()]
        sys.exit(f"Lỗi từ Odoo: {dong[-1] if dong else e.faultString}")
    except (ConnectionError, OSError) as e:
        sys.exit(f"Không kết nối được Odoo: {e}. Kiểm tra docker compose ps và --url")
