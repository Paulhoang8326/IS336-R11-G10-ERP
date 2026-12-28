#!/usr/bin/env python3
"""Cấu hình hai tài khoản bán hàng cho luồng duyệt công nợ (docs/credit_hold.md) và người phụ trách khách.

1. Tài khoản "Quản lý bán hàng" (ql_ban_hang): Sales / Administrator (sales_team.group_sale_manager),
   có quyền duyệt/từ chối đơn chờ duyệt công nợ và tự xác nhận thẳng.
2. Tài khoản "NV kinh doanh" (nv_kinh_doanh): chỉ Sales / User: Own Documents Only
   (sales_team.group_sale_salesman), không có quyền quản lý bán hàng.
3. Người phụ trách: khách chưa có Salesperson thì gán nv_kinh_doanh. Đơn bán của admin hoặc chưa có ai phụ trách
   thì chuyển cho Salesperson của khách. nv_kinh_doanh chỉ thấy đơn của mình, không gán thì danh sách đơn trống.
   Khách và đơn đã có người phụ trách khác thì giữ nguyên. Không gửi email báo giao việc.

Chạy lại không đổi gì nếu đã đúng. Nhóm của hai tài khoản được ghi đè đúng như trên (thừa nhóm thì bỏ).
Mật khẩu lấy từ biến môi trường QL_BAN_HANG_PASSWORD và NV_KINH_DOANH_PASSWORD; không có thì tạo tài khoản
chưa có mật khẩu (chưa đăng nhập được), đặt sau bằng cách chạy lại khi đã có biến. Mật khẩu không được in ra.

    python scripts/setup_sales.py --db pl_moc

Mật khẩu admin như scripts/seminar3: ODOO_PASSWORD, không có thì hỏi.
"""

import argparse
import os
import sys
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

from chung import URL, ket_noi  # noqa: E402
from setup_purchase import nhom_mong_doi, res_id  # noqa: E402

# login -> (tên, email, xmlid nhóm, biến môi trường chứa mật khẩu).
TAI_KHOAN = {
    "ql_ban_hang": (
        "Quản lý bán hàng",
        "ql_ban_hang@example.com",
        ["base.group_user", "sales_team.group_sale_manager"],
        "QL_BAN_HANG_PASSWORD",
    ),
    "nv_kinh_doanh": (
        "NV kinh doanh",
        "nv_kinh_doanh@example.com",
        ["base.group_user", "sales_team.group_sale_salesman"],
        "NV_KINH_DOANH_PASSWORD",
    ),
}
QL_BAN_HANG, NV_KINH_DOANH = "ql_ban_hang", "nv_kinh_doanh"


def tai_khoan(od, url, db, login):
    ten, email, xmlids, bien = TAI_KHOAN[login]
    nhom = [res_id(od, x) for x in xmlids]
    mk = os.environ.get(bien)
    co = od.search_read(
        "res.users",
        [("login", "=", login), ("active", "in", [True, False])],
        ["active", "name", "email", "groups_id"],
    )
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
        if set(u["groups_id"]) != nhom_mong_doi(od, xmlids):
            sua["groups_id"] = [(6, 0, nhom)]
        if mk and not xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/common").authenticate(db, login, mk, {}):
            sua["password"] = mk
        if sua:
            od("res.users", "write", [u["id"]], sua)
        viec = ("sửa " + ", ".join(sorted(sua))) if sua else "không đổi"
    return f"{login}: {viec}" + ("" if mk else f"; chưa có {bien} nên chưa đặt mật khẩu")


def phu_trach(od):
    """Gán Salesperson cho khách còn thiếu, rồi chuyển đơn của admin / chưa có ai cho Salesperson của khách."""
    im_lang = {"mail_auto_subscribe_no_notify": True}
    nv = od.search_read("res.users", [("login", "=", NV_KINH_DOANH)], ["id"])[0]["id"]
    don = od.search_read("sale.order", [("user_id", "in", [False, od.uid])], ["partner_id"])
    lien_he = sorted({d["partner_id"][0] for d in don})
    cong_ty = {p["id"]: p["commercial_partner_id"][0]
               for p in od("res.partner", "read", lien_he, fields=["commercial_partner_id"])} if lien_he else {}
    # Khách tạo tay có thể chưa có customer_rank, nên lấy thêm khách của các đơn trên.
    khach = od("res.partner", "search", ["&", ("user_id", "=", False), "|", ("id", "in", list(cong_ty.values())),
                                         "&", ("customer_rank", ">", 0), ("parent_id", "=", False)],
               context={"active_test": False})
    if khach:
        od("res.partner", "write", khach, {"user_id": nv}, context=im_lang)

    nguoi = {p["id"]: p["user_id"][0] for p in od("res.partner", "read", sorted(set(cong_ty.values())),
                                                  fields=["user_id"])} if cong_ty else {}
    theo_nguoi = {}
    for d in don:
        moi = nguoi[cong_ty[d["partner_id"][0]]]
        if moi != od.uid:
            theo_nguoi.setdefault(moi, []).append(d["id"])
    for uid, ids in theo_nguoi.items():
        od("sale.order", "write", ids, {"user_id": uid}, context=im_lang)
    return f"gán {len(khach)} khách, chuyển {sum(map(len, theo_nguoi.values()))} đơn bán"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--db", required=True)
    args = p.parse_args()
    url = args.url.rstrip("/")
    od = ket_noi(url, args.db)
    for login in TAI_KHOAN:
        print(f"Tài khoản {tai_khoan(od, url, args.db, login)}")
    print(f"Người phụ trách: {phu_trach(od)}")


if __name__ == "__main__":
    main()
