#!/usr/bin/env python3
"""Chuẩn bị Odoo cho portal khách hàng: user kỹ thuật portal_api và file portal/backend/.env.

portal/backend (NestJS) đọc dữ liệu của khách bằng một user nội bộ riêng, không dùng admin. Script:
- tạo (hoặc cập nhật quyền) user portal_api: Sales "All Documents", Inventory User, Invoicing
  (Billing). Đủ để đọc đơn, phiếu xuất, lô, tuyến giao, hóa đơn, tải PDF, tạo báo giá nháp và activity.
  portal_api cần email (người gửi thông báo khi đơn gán cho NVKD): lấy email công ty hoặc --email;
- đặt mật khẩu ngẫu nhiên cho portal_api, ghi vào portal/backend/.env (file bị .gitignore, không commit);
- portal/backend/.env chưa có thì tạo từ portal/backend/.env.example, sinh JWT_SECRET ngẫu nhiên.

Chạy lại được: giữ mật khẩu đã có trong portal/backend/.env, chỉ cập nhật nhóm quyền.

    python scripts/setup_portal.py                 # database pl_moc
    python scripts/setup_portal.py --db ten_db

Mật khẩu admin Odoo lấy từ ODOO_PASSWORD, không có thì hỏi.
"""

import argparse
import getpass
import os
import re
import secrets
import sys
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / "portal" / "backend" / ".env"
ENV_EXAMPLE = ROOT / "portal" / "backend" / ".env.example"
LOGIN = "portal_api"
# Odoo cần email người gửi khi đơn từ portal gán cho NVKD (thông báo, chatter). Địa chỉ .invalid không gửi đi đâu.
EMAIL_MAC_DINH = "portal-api@example.invalid"
NHOM = [
    "base.group_user",
    "sales_team.group_sale_salesman_all_leads",
    "stock.group_stock_user",
    "account.group_account_invoice",
]


def doc_env(path):
    vals = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^([A-Z0-9_]+)=(.*)$", line.strip())
            if m:
                vals[m.group(1)] = m.group(2)
    return vals


def dat_env(path, cap_nhat):
    """Ghi đè giá trị các khóa trong cap_nhat, giữ nguyên dòng khác; khóa chưa có thì thêm cuối file."""
    dong = path.read_text(encoding="utf-8").splitlines()
    con = dict(cap_nhat)
    for i, line in enumerate(dong):
        k = line.split("=", 1)[0].strip()
        if k in con:
            dong[i] = f"{k}={con.pop(k)}"
    dong += [f"{k}={v}" for k, v in con.items()]
    path.write_text("\n".join(dong) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://localhost:8069")
    ap.add_argument("--db", default="pl_moc")
    ap.add_argument("--user", default="admin")
    ap.add_argument("--email", help=f"email của portal_api (mặc định email công ty, không có thì {EMAIL_MAC_DINH})")
    args = ap.parse_args()

    pw = os.environ.get("ODOO_PASSWORD") or getpass.getpass(f"Mật khẩu Odoo của {args.user}: ")
    common = xmlrpc.client.ServerProxy(f"{args.url}/xmlrpc/2/common", allow_none=True)
    uid = common.authenticate(args.db, args.user, pw, {})
    if not uid:
        sys.exit(f"Đăng nhập {args.db} bằng {args.user} thất bại")
    obj = xmlrpc.client.ServerProxy(f"{args.url}/xmlrpc/2/object", allow_none=True)

    def od(model, method, *a, **kw):
        return obj.execute_kw(args.db, uid, pw, model, method, list(a), kw)

    nhom_ids = []
    for xmlid in NHOM:
        module, name = xmlid.split(".")
        r = od("ir.model.data", "search_read", [("module", "=", module), ("name", "=", name)], fields=["res_id"])
        if not r:
            sys.exit(f"Không thấy nhóm {xmlid}: module {module} đã cài chưa?")
        nhom_ids.append(r[0]["res_id"])

    if not ENV.exists():
        ENV.write_text(ENV_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Tạo {ENV.relative_to(ROOT)} từ .env.example")
    env = doc_env(ENV)
    mat_khau = env.get("ODOO_PASSWORD") if env.get("ODOO_USER") == LOGIN and env.get("ODOO_PASSWORD") else None
    mat_khau = mat_khau or secrets.token_urlsafe(24)

    u = od("res.users", "search_read", [("login", "=", LOGIN)], fields=["id", "email"], context={"active_test": False})
    email = args.email or (u and u[0]["email"]) or od("res.company", "search_read", [], fields=["email"], limit=1)[0]["email"] \
        or EMAIL_MAC_DINH
    vals = {"groups_id": [(4, g) for g in nhom_ids], "active": True, "password": mat_khau, "email": email}
    if u:
        od("res.users", "write", [u[0]["id"]], vals)
        print(f"Cập nhật user {LOGIN} (id {u[0]['id']})")
    else:
        uid_moi = od("res.users", "create", {"name": "Portal API (kỹ thuật)", "login": LOGIN, **vals,
                                             "groups_id": [(6, 0, nhom_ids)]})
        print(f"Tạo user {LOGIN} (id {uid_moi})")
    if not common.authenticate(args.db, LOGIN, mat_khau, {}):
        sys.exit(f"{LOGIN} không đăng nhập được sau khi đặt mật khẩu")

    cap_nhat = {"ODOO_DB": args.db, "ODOO_USER": LOGIN, "ODOO_PASSWORD": mat_khau}
    if not env.get("JWT_SECRET") or env.get("JWT_SECRET", "").startswith("change-me"):
        cap_nhat["JWT_SECRET"] = secrets.token_urlsafe(48)
    dat_env(ENV, cap_nhat)
    print(f"Đã ghi ODOO_DB, ODOO_USER, ODOO_PASSWORD{', JWT_SECRET' if 'JWT_SECRET' in cap_nhat else ''} "
          f"vào {ENV.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
