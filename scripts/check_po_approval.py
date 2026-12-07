#!/usr/bin/env python3
"""Kiểm tra bước Giám đốc duyệt đơn mua trên bản nhân bản của database chính, xong thì xóa bản đó.

Nhân bản pl_moc thành pl_po_approval_check rồi làm lần lượt (đơn mua của Wilmar, NCC01):

0. Cấu hình: công ty để po_double_validation = two_step, ngưỡng 0; tài khoản giam_doc có Purchase /
   Administrator, nv_mua_hang chỉ có Purchase / User và Inventory / User, không có Purchase / Administrator.
   Trên bản nhân bản, admin đặt mật khẩu ngẫu nhiên cho hai tài khoản để script đăng nhập bằng chính họ
   (pl_moc không bị đụng, không cần biết mật khẩu thật).
1. NV mua hàng tạo đơn A (10 thùng) và xác nhận: đơn phải ở "to approve", chưa có phiếu nhập. NV mua hàng
   bấm Approve: đơn vẫn "to approve" (không tự duyệt được).
2. Giám đốc bấm Approve đơn A: "purchase", có đúng 1 phiếu nhập.
3. NV mua hàng tạo và xác nhận đơn B; Giám đốc bấm Cancel: "cancel", không có phiếu nhập.
4. NV mua hàng tạo đơn C rất nhỏ (1 đơn vị, đơn giá 1 đ) và xác nhận: vẫn phải "to approve". Ra thẳng
   "purchase" nghĩa là ngưỡng tiền đang khác 0 hoặc NV mua hàng có quyền duyệt: FAIL.

Cuối cùng in bảng từng bước PASS/FAIL kèm số đơn. Sai điều nào thì in FAIL, mã thoát khác 0.

    python scripts/check_po_approval.py
    python scripts/check_po_approval.py --keep   # giữ database check để xem trên giao diện

Mật khẩu như scripts/seminar3: admin lấy từ ODOO_PASSWORD, master từ ODOO_MASTER_PASSWORD hoặc
config/odoo.conf.
"""

import argparse
import getpass
import os
import secrets
import sys
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

import check_o2c  # noqa: E402
from chung import DB_CHINH, URL, Odoo, QuanLyDb, goi, ket_noi, kiem  # noqa: E402
from seed_import import doc_csv, so  # noqa: E402
from setup_purchase import DUYET, GIAM_DOC, NV_MUA, TAI_KHOAN, nhom_mong_doi, res_id  # noqa: E402

DB_CHECK = "pl_po_approval_check"
SEED = ROOT / "seed" / "demo"
NCC = "NCC01"
THUNG = 10


class Bang(check_o2c.Bang):
    BUOC = ["Cấu hình duyệt, hai tài khoản", "NV mua hàng xác nhận: chờ duyệt", "Giám đốc duyệt",
            "Giám đốc hủy", "Đơn rất nhỏ vẫn chờ duyệt"]


class Duyet:
    def __init__(self, od, url, db):
        self.od, self.url, self.db = od, url, db
        self.nv = self.gd = None
        self.don = {}

    def buoc_0(self):
        od = self.od
        ct = od("res.users", "read", [od.uid], fields=["company_id"])[0]["company_id"][0]
        duyet = od("res.company", "read", [ct], fields=list(DUYET))[0]
        kiem(all(duyet[k] == v for k, v in DUYET.items()),
             f"công ty đang {duyet['po_double_validation']}, ngưỡng {duyet['po_double_validation_amount']:g}: "
             f"chạy scripts/setup_purchase.py --db {DB_CHINH}")
        quan_ly = res_id(od, "purchase.group_purchase_manager")
        mk = {}
        for login, (ten, _, xmlids, _) in TAI_KHOAN.items():
            u = od.search_read("res.users", [("login", "=", login), ("active", "=", True)], ["groups_id"])
            kiem(u, f"không có tài khoản {login}: chạy scripts/setup_purchase.py --db {DB_CHINH}")
            kiem(set(u[0]["groups_id"]) == nhom_mong_doi(od, xmlids), f"{login} sai nhóm quyền")
            mk[login] = secrets.token_urlsafe(16)
            od("res.users", "write", [u[0]["id"]], {"password": mk[login]})
        nv = od.search_read("res.users", [("login", "=", NV_MUA)], ["groups_id"])[0]
        kiem(quan_ly not in nv["groups_id"], f"{NV_MUA} có Purchase / Administrator")
        self.nv = Odoo(self.url, self.db, NV_MUA, mk[NV_MUA])
        self.gd = Odoo(self.url, self.db, GIAM_DOC, mk[GIAM_DOC])

        ncc = od.search_read("res.partner", [("ref", "=", NCC), ("parent_id", "=", False)], ["name"])
        kiem(ncc, f"không có nhà cung cấp {NCC}")
        self.ncc = ncc[0]
        r = next(r for r in doc_csv(SEED / "san_pham.csv") if r["ma_ncc"] == NCC)
        sp = od.search_read("product.product", [("default_code", "=", r["ma_sp"])], ["display_name"])
        kiem(sp, f"không có sản phẩm {r['ma_sp']}")
        self.sp = dict(sp[0], n=max(1, so(r["so_dvt_moi_thung"], True) or 1))
        print(f"Nhà cung cấp {self.ncc['name']}, sản phẩm {self.sp['display_name']}")
        return f"{DUYET['po_double_validation']}, ngưỡng 0; {GIAM_DOC}, {NV_MUA} đúng nhóm"

    # ------------------------------------------------------------------ thao tác chung

    def tao_va_xac_nhan(self, ten, so_luong, don_gia=None):
        """NV mua hàng tạo đơn và bấm Confirm Order. Trả về (id, tên, trạng thái, tổng tiền)."""
        dong = {"product_id": self.sp["id"], "product_qty": so_luong}
        if don_gia is not None:
            dong["price_unit"] = don_gia
        po = self.nv("purchase.order", "create", {"partner_id": self.ncc["id"], "order_line": [(0, 0, dong)]})
        goi(self.nv, "purchase.order", "button_confirm", [po])
        r = self.doc(po)
        self.don[ten] = r
        print(f"  {r['name']}: {so_luong:g} x {self.sp['display_name']}, {r['amount_total']:,.0f} đ, {r['state']}")
        return r

    def doc(self, po):
        return self.od("purchase.order", "read", [po], fields=["name", "state", "amount_total", "picking_ids",
                                                               "user_id"])[0]

    # ------------------------------------------------------------------ các bước

    def buoc_1(self):
        r = self.tao_va_xac_nhan("A", THUNG * self.sp["n"])
        kiem(r["state"] == "to approve", f"{r['name']}: {r['state']}, mong đợi to approve")
        kiem(not r["picking_ids"], f"{r['name']} chưa duyệt đã có phiếu nhập")
        goi(self.nv, "purchase.order", "button_approve", [r["id"]])
        r = self.doc(r["id"])
        kiem(r["state"] == "to approve", f"{NV_MUA} tự duyệt được {r['name']}: {r['state']}")
        return f"{r['name']} {r['amount_total']:,.0f} đ: to approve; {NV_MUA} bấm Approve không đổi"

    def buoc_2(self):
        r = self.don["A"]
        goi(self.gd, "purchase.order", "button_approve", [r["id"]])
        r = self.doc(r["id"])
        kiem(r["state"] == "purchase", f"{r['name']}: {r['state']} sau khi Giám đốc duyệt")
        kiem(len(r["picking_ids"]) == 1, f"{r['name']}: {len(r['picking_ids'])} phiếu nhập")
        nhap = self.od("stock.picking", "read", r["picking_ids"], fields=["name"])[0]["name"]
        return f"{r['name']}: purchase, phiếu nhập {nhap}"

    def buoc_3(self):
        r = self.tao_va_xac_nhan("B", THUNG * self.sp["n"])
        kiem(r["state"] == "to approve", f"{r['name']}: {r['state']}, mong đợi to approve")
        goi(self.gd, "purchase.order", "button_cancel", [r["id"]])
        r = self.doc(r["id"])
        kiem(r["state"] == "cancel", f"{r['name']}: {r['state']} sau khi Giám đốc hủy")
        kiem(not r["picking_ids"], f"{r['name']} đã hủy vẫn có phiếu nhập")
        return f"{r['name']}: to approve -> cancel"

    def buoc_4(self):
        r = self.tao_va_xac_nhan("C", 1, don_gia=1)
        kiem(r["state"] == "to approve",
             f"{r['name']} {r['amount_total']:,.0f} đ ra thẳng {r['state']}: ngưỡng duyệt khác 0 hoặc {NV_MUA} "
             f"có quyền duyệt")
        return f"{r['name']} {r['amount_total']:,.0f} đ: to approve"

    def chay(self, bang):
        for so_buoc in range(5):
            bang.chay(so_buoc, getattr(self, f"buoc_{so_buoc}"))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--src", default=DB_CHINH)
    p.add_argument("--db", default=DB_CHECK)
    p.add_argument("--keep", action="store_true", help="không xóa database check")
    args = p.parse_args()
    # --db bị xóa trước và sau khi chạy: không cho trỏ vào database chính hay database nguồn.
    kiem(args.db not in (args.src, DB_CHINH), f"--db phải khác --src và {DB_CHINH}")

    url = args.url.rstrip("/")
    ql = QuanLyDb(url)
    if not os.environ.get("ODOO_PASSWORD"):
        os.environ["ODOO_PASSWORD"] = getpass.getpass("Mật khẩu Odoo của admin: ")
    ql.xoa(args.db)
    ql.nhan_ban(args.src, args.db)
    print(f"Đã nhân bản {args.src} thành {args.db}")
    bang = Bang()
    try:
        Duyet(ket_noi(url, args.db), url, args.db).chay(bang)
    finally:
        bang.in_ra()
        if args.keep:
            print(f"\nGiữ database {args.db}")
        else:
            ql.xoa(args.db)
            print(f"\nĐã xóa {args.db}")
    print("PASS: mọi đơn mua của NV mua hàng chờ Giám đốc duyệt, Giám đốc duyệt và hủy được")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        sys.exit(f"FAIL: {e}")
    except xmlrpc.client.Fault as e:
        sys.exit(f"Lỗi từ Odoo: {check_o2c.loi_odoo(e)}")
    except (ConnectionError, OSError) as e:
        sys.exit(f"Không kết nối được Odoo: {e}. Kiểm tra docker compose ps và --url")
