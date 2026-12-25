#!/usr/bin/env python3
"""In ma trận vai trò x chức năng (markdown) từ quyền thật trong database, cho docs/phan_quyen.md.

Với mỗi tài khoản nghiệp vụ, lấy mọi nhóm của tài khoản (Odoo lưu cả nhóm kéo theo trong groups_id), rồi gộp
ir.model.access của các nhóm đó trên từng model: Odoo cũng gộp như vậy khi kiểm quyền. Ký hiệu: X tạo, S sửa,
Đ đọc, Xóa; "-" là không có quyền gì. Luật bản ghi (ir.rule, vd. NVKD chỉ thấy đơn của mình) và các nút cần nhóm
riêng (duyệt đơn mua, duyệt công nợ, áp dụng kiểm kê) không nằm trong bảng này, docs/phan_quyen.md ghi riêng.

    python scripts/quyen_vai_tro.py --db pl_moc_new

Chỉ đọc database. Mật khẩu admin như scripts/seminar3: ODOO_PASSWORD, không có thì hỏi.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

from chung import URL, ket_noi  # noqa: E402

VAI_TRO = ["giam_doc", "nv_mua_hang", "ql_ban_hang", "nv_kinh_doanh", "ke_toan", "thu_kho", "dieu_phoi",
           "quan_ly_kho", "may_quet_kho", "portal_api"]
CHUC_NANG = [
    ("Đơn mua", "purchase.order"),
    ("Quy tắc tồn Min/Max", "stock.warehouse.orderpoint"),
    ("Đơn bán", "sale.order"),
    ("Hóa đơn, bút toán", "account.move"),
    ("Thanh toán", "account.payment"),
    ("Phiếu kho", "stock.picking"),
    ("Lô phiếu (Batch Transfer)", "stock.picking.batch"),
    ("Lô hàng, hạn dùng", "stock.lot"),
    ("Tồn kho (quant)", "stock.quant"),
    ("Kế hoạch giao hàng", "pl.delivery.plan"),
    ("Chuyến, điểm giao", "pl.delivery.trip"),
    ("Xe giao hàng", "pl.vehicle"),
    ("Sản phẩm", "product.template"),
    ("Khách hàng, NCC", "res.partner"),
    ("Nhật ký thay đổi", "auditlog.log"),
]
QUYEN = [("perm_create", "X"), ("perm_write", "S"), ("perm_read", "Đ"), ("perm_unlink", "Xóa")]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--db", required=True)
    args = p.parse_args()
    od = ket_noi(args.url.rstrip("/"), args.db)

    users = {u["login"]: u for u in od.search_read("res.users", [("login", "in", VAI_TRO)], ["login", "groups_id"])}
    vai = [v for v in VAI_TRO if v in users]
    thieu = [v for v in VAI_TRO if v not in users]
    acl = od.search_read("ir.model.access", [("model_id.model", "in", [m for _, m in CHUC_NANG]), ("active", "=", True)],
                         ["model_id", "group_id"] + [q for q, _ in QUYEN])
    model = {r["id"]: r["model"] for r in od.search_read("ir.model", [("model", "in", [m for _, m in CHUC_NANG])],
                                                          ["model"])}

    def o(login, m):
        nhom = set(users[login]["groups_id"])
        co = {k for r in acl if model.get(r["model_id"][0]) == m and (not r["group_id"] or r["group_id"][0] in nhom)
              for k, _ in QUYEN if r[k]}
        return " ".join(ky for k, ky in QUYEN if k in co) or "-"

    print(f"Database {args.db}." + (f" Không có tài khoản: {', '.join(thieu)}." if thieu else ""))
    print()
    print("| Chức năng | Model | " + " | ".join(f"`{v}`" for v in vai) + " |")
    print("| --- | --- | " + " | ".join("---" for _ in vai) + " |")
    for ten, m in CHUC_NANG:
        print(f"| {ten} | `{m}` | " + " | ".join(o(v, m) for v in vai) + " |")


if __name__ == "__main__":
    main()
