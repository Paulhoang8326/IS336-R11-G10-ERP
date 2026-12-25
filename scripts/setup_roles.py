#!/usr/bin/env python3
"""Tài khoản kế toán, thủ kho, điều phối giao hàng, quản lý kho (docs/phan_quyen.md).

1. "Kế toán" (ke_toan): Invoicing / Administrator và Accounting (account.group_account_user, để vào menu báo cáo
   OCA như tuổi nợ, sổ cái); xem mọi đơn bán (Sales / User: All Documents) và Purchase / User để lập hóa đơn
   bán từ đơn đã giao, hóa đơn NCC từ đơn mua. Không có quyền kho.
2. "Thủ kho" (thu_kho): Inventory / User. Nhận hàng, soạn hàng, ghi số đếm kiểm kê, chỉ đọc kế hoạch giao hàng.
   Không Validate được phiếu giao khách, không Apply được kiểm kê.
3. "Điều phối giao hàng" (dieu_phoi): nhóm Điều phối giao hàng của pl_delivery_route (kéo theo Inventory / User).
   Lập, sửa, xác nhận, xóa kế hoạch giao hàng; ghi số khách thực nhận và Validate phiếu giao khách.
4. "Quản lý kho" (quan_ly_kho): Inventory / Administrator. Duyệt (Apply) chênh lệch kiểm kê, cấu hình kho.

Chạy lại không đổi gì nếu đã đúng. Nhóm của bốn tài khoản được ghi đè đúng như trên (thừa nhóm thì bỏ).
Mật khẩu lấy từ biến môi trường KE_TOAN_PASSWORD, THU_KHO_PASSWORD, DIEU_PHOI_PASSWORD,
QUAN_LY_KHO_PASSWORD; không có thì tạo tài khoản
chưa có mật khẩu (chưa đăng nhập được), đặt sau bằng cách chạy lại khi đã có biến. Mật khẩu không được in ra và
phải dài ít nhất 10 ký tự khi database đã chạy setup_security.py.

    python scripts/setup_roles.py --db pl_moc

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

NHOM_DIEU_PHOI = "pl_delivery_route.group_delivery_dispatcher"
# login -> (tên, email, xmlid nhóm, biến môi trường chứa mật khẩu).
TAI_KHOAN = {
    "ke_toan": (
        "Kế toán",
        "ke_toan@example.com",
        ["base.group_user", "account.group_account_manager", "account.group_account_user",
         "sales_team.group_sale_salesman_all_leads", "purchase.group_purchase_user"],
        "KE_TOAN_PASSWORD",
    ),
    "thu_kho": (
        "Thủ kho",
        "thu_kho@example.com",
        ["base.group_user", "stock.group_stock_user"],
        "THU_KHO_PASSWORD",
    ),
    "dieu_phoi": (
        "Điều phối giao hàng",
        "dieu_phoi@example.com",
        ["base.group_user", NHOM_DIEU_PHOI],
        "DIEU_PHOI_PASSWORD",
    ),
    "quan_ly_kho": (
        "Quản lý kho",
        "quan_ly_kho@example.com",
        ["base.group_user", "stock.group_stock_manager"],
        "QUAN_LY_KHO_PASSWORD",
    ),
}
KE_TOAN, THU_KHO, DIEU_PHOI, QUAN_LY_KHO = "ke_toan", "thu_kho", "dieu_phoi", "quan_ly_kho"


def tai_khoan(od, url, db, login, ds=TAI_KHOAN):
    """Tạo hoặc sửa tài khoản `login` theo `ds` (cùng dạng TAI_KHOAN). Trả về một dòng mô tả việc đã làm."""
    ten, email, xmlids, bien = ds[login]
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
        if set(u["groups_id"]) != nhom_mong_doi(od, xmlids):
            sua["groups_id"] = [(6, 0, nhom)]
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
    for login in TAI_KHOAN:
        print(f"Tài khoản {tai_khoan(od, url, args.db, login)}")


if __name__ == "__main__":
    try:
        main()
    except xmlrpc.client.Fault as e:
        dong = [d for d in e.faultString.strip().splitlines() if d.strip()]
        sys.exit(f"Lỗi từ Odoo: {dong[-1] if dong else e.faultString}")
