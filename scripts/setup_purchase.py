#!/usr/bin/env python3
"""Cấu hình duyệt đơn mua và hai tài khoản mua hàng (docs/p2p_check.md, mục "Duyệt đơn mua").

1. Công ty: Purchase Settings > Order Approval bật, ngưỡng 0 (po_double_validation = two_step,
   po_double_validation_amount = 0). Mọi đơn mua do người không có quyền Purchase / Administrator xác nhận
   đều dừng ở "To Approve", kể cả đơn vài nghìn đồng.
2. Tài khoản "Giám đốc" (giam_doc): Purchase / Administrator, người duyệt. Thêm Sales / Administrator,
   Inventory / Administrator và quyền đọc Invoicing (account.group_account_readonly) để xem Sales, Inventory,
   Invoicing và đủ các dashboard: Odoo chỉ mở dashboard bán hàng và kho cho hai nhóm Administrator đó.
3. Tài khoản "NV mua hàng" (nv_mua_hang): chỉ Purchase / User và Inventory / User (mức thấp nhất của
   Inventory, để xem tồn và dự báo khi lập đơn).

Chạy lại không đổi gì nếu đã đúng. Nhóm của hai tài khoản được ghi đè đúng như trên (thừa nhóm thì bỏ).
Mật khẩu lấy từ biến môi trường GIAM_DOC_PASSWORD và NV_MUA_HANG_PASSWORD; không có thì tạo tài khoản chưa
có mật khẩu (chưa đăng nhập được), đặt sau bằng cách chạy lại khi đã có biến.

    python scripts/setup_purchase.py --db pl_moc

Mật khẩu admin như scripts/seminar3: ODOO_PASSWORD, không có thì hỏi.
"""

import argparse
import os
import sys
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

from chung import URL, ket_noi  # noqa: E402

DUYET = {"po_double_validation": "two_step", "po_double_validation_amount": 0.0}

# login -> (tên, email, xmlid nhóm, biến môi trường chứa mật khẩu). Email cùng tên miền với admin: người
# xác nhận đơn được Odoo ghi tin nhắn vào đơn, cần có email.
TAI_KHOAN = {
    "giam_doc": ("Giám đốc", "giam_doc@example.com",
                 ["base.group_user", "purchase.group_purchase_manager", "sales_team.group_sale_manager",
                  "stock.group_stock_manager", "account.group_account_readonly"], "GIAM_DOC_PASSWORD"),
    "nv_mua_hang": ("NV mua hàng", "nv_mua_hang@example.com",
                    ["base.group_user", "purchase.group_purchase_user", "stock.group_stock_user"],
                    "NV_MUA_HANG_PASSWORD"),
}
GIAM_DOC, NV_MUA = "giam_doc", "nv_mua_hang"


def res_id(od, xmlid):
    module, ten = xmlid.split(".")
    r = od.search_read("ir.model.data", [("module", "=", module), ("name", "=", ten)], ["res_id"])
    if not r:
        sys.exit(f"Không có {xmlid}: chưa cài module {module}")
    return r[0]["res_id"]


def nhom_mong_doi(od, xmlids):
    """Nhóm ghi trực tiếp kèm mọi nhóm kéo theo (implied_ids, đệ quy): Odoo lưu cả hai vào groups_id."""
    ids = {res_id(od, x) for x in xmlids}
    hang = list(ids)
    while hang:
        moi = {i for g in od("res.groups", "read", hang, fields=["implied_ids"]) for i in g["implied_ids"]} - ids
        ids |= moi
        hang = list(moi)
    return ids


def cau_hinh_duyet(od):
    ct = od("res.users", "read", [od.uid], fields=["company_id"])[0]["company_id"][0]
    hien = od("res.company", "read", [ct], fields=list(DUYET))[0]
    doi = {k: v for k, v in DUYET.items() if hien[k] != v}
    if doi:
        od("res.company", "write", [ct], doi)
    return ", ".join(f"{k} {hien[k]!r} -> {v!r}" for k, v in doi.items()) or "không đổi"


def tai_khoan(od, url, db, login):
    ten, email, xmlids, bien = TAI_KHOAN[login]
    nhom = [res_id(od, x) for x in xmlids]
    mk = os.environ.get(bien)
    co = od.search_read("res.users", [("login", "=", login), ("active", "in", [True, False])],
                        ["active", "name", "email", "groups_id"])
    if not co:
        gia_tri = {"name": ten, "login": login, "email": email, "groups_id": [(6, 0, nhom)]}
        if mk:
            gia_tri["password"] = mk
        od("res.users", "create", gia_tri)
        viec = "tạo mới"
    else:
        u, sua = co[0], {}
        if not u["active"]:
            sua["active"] = True
        if u["name"] != ten:
            sua["name"] = ten
        if not u["email"]:
            sua["email"] = email
        # Ghi đè nhóm khi thiếu nhóm cần có hoặc thừa nhóm ngoài phần kéo theo: tài khoản chỉ giữ đúng quyền.
        if set(u["groups_id"]) != nhom_mong_doi(od, xmlids):
            sua["groups_id"] = [(6, 0, nhom)]
        # Mật khẩu chỉ ghi khi đăng nhập bằng mật khẩu đang đặt không được: chạy lại không đổi gì.
        if mk and not xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/common").authenticate(db, login, mk, {}):
            sua["password"] = mk
        if sua:
            od("res.users", "write", [u["id"]], sua)
        viec = ("sửa " + ", ".join(sorted(sua))) if sua else "không đổi"
    return f"{login}: {viec}" + ("" if mk else f"; chưa có {bien} nên chưa đặt mật khẩu")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--db", required=True)
    args = p.parse_args()
    url = args.url.rstrip("/")
    od = ket_noi(url, args.db)
    print(f"Duyệt đơn mua: {cau_hinh_duyet(od)}")
    for login in TAI_KHOAN:
        print(f"Tài khoản {tai_khoan(od, url, args.db, login)}")


if __name__ == "__main__":
    main()
