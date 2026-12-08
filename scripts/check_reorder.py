#!/usr/bin/env python3
"""Kiểm tra quy tắc tồn Min/Max (stock.warehouse.orderpoint) trên bản nhân bản của database chính, xong thì xóa.

Nhân bản pl_moc thành pl_reorder_check rồi làm lần lượt:

0. Chuẩn bị: module pl_purchase_replenish (cài trên bản nhân bản nếu nguồn thiếu); mỗi dòng của
   seed/demo/reorder_rules.csv có đúng một quy tắc tồn Manual tại PL/Stock, đúng Min, Max, bội số; lead time của
   dòng bằng Delivery Lead Time (seller_ids.delay) của sản phẩm; sản phẩm có route Buy. Duyệt đơn mua đang bật
   (two_step, ngưỡng 0). Admin đặt mật khẩu ngẫu nhiên cho nv_mua_hang, giam_doc trên bản nhân bản.
   Chọn quy tắc có Min nhỏ nhất.
1. (a) Admin tạo và xác nhận đơn bán đủ lớn (số thùng chẵn) để tồn dự báo xuống dưới Min.
2. (b) qty_to_order = Max - tồn dự báo, làm tròn lên theo bội số. Thêm một đơn bán 1 đơn vị lẻ: Odoo 18 làm tròn
   số cần đặt XUỐNG theo bội số khi có Max (không vượt Max), script kiểm đúng cách đó và tồn sau khi đặt vẫn
   không dưới Min.
3. (c) Đăng nhập nv_mua_hang, đọc quy tắc như màn hình Replenishment, gọi action_replenish: có đúng một RFQ
   nháp mới, đúng NCC của sản phẩm, đúng số lượng; quy tắc hết số cần đặt.
4. (d) nv_mua_hang bấm Confirm Order trên RFQ đó: state = to approve (chờ Giám đốc duyệt).

Cuối cùng in bảng từng bước PASS/FAIL. Sai điều nào thì in FAIL, mã thoát khác 0.

    python scripts/check_reorder.py
    python scripts/check_reorder.py --keep   # giữ database check để xem trên giao diện

Mật khẩu như scripts/seminar3: admin lấy từ ODOO_PASSWORD, master từ ODOO_MASTER_PASSWORD hoặc
config/odoo.conf.
"""

import argparse
import getpass
import math
import os
import secrets
import sys
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

import check_o2c  # noqa: E402
from chung import DB_CHINH, URL, Odoo, QuanLyDb, cai_module, goi, ket_noi, kiem  # noqa: E402
from seed_import import doc_csv, so  # noqa: E402
from setup_purchase import DUYET, GIAM_DOC, NV_MUA  # noqa: E402

DB_CHECK = "pl_reorder_check"
SEED = ROOT / "seed" / "demo"
MODULES = ["pl_purchase_replenish"]
TRUONG_OP = ["product_id", "location_id", "trigger", "product_min_qty", "product_max_qty", "qty_multiple",
             "qty_forecast", "qty_to_order", "route_id", "name"]


class Bang(check_o2c.Bang):
    BUOC = ["Quy tắc tồn, lead time, quyền", "a. Bán để dự báo dưới Min", "b. Số cần đặt lên Max, theo bội số",
            "c. NV mua hàng tạo RFQ", "d. NV mua hàng xác nhận RFQ"]


class Reorder:
    def __init__(self, od, url, db):
        self.od, self.url, self.db = od, url, db

    def doc_op(self, od=None, op_id=None):
        return (od or self.od)("stock.warehouse.orderpoint", "read", [op_id or self.op["id"]], fields=TRUONG_OP)[0]

    # ------------------------------------------------------------------ bước 0

    def buoc_0(self, thieu_nguon):
        od = self.od
        vua_cai = cai_module(od, *MODULES)
        print(f"Module nguồn thiếu: {', '.join(thieu_nguon) or 'không'}; vừa cài: {', '.join(vua_cai) or 'không'}")
        kiem(set(vua_cai) <= set(thieu_nguon), f"{self.db} phải cài {vua_cai}, khác với phần nguồn thiếu")

        kho = od.search_read("stock.warehouse", [("code", "=", "PL")], ["lot_stock_id"])
        kiem(kho, "không có kho PL")
        ton = kho[0]["lot_stock_id"][0]
        buy = od.search_read("ir.model.data", [("module", "=", "purchase_stock"), ("name", "=", "route_warehouse0_buy")],
                             ["res_id"])[0]["res_id"]
        rr = doc_csv(SEED / "reorder_rules.csv")
        sp = {p["default_code"]: p for p in od.search_read("product.product", [("default_code", "in", [r["ma_sp"] for r in rr])],
                                                           ["default_code", "product_tmpl_id", "route_ids", "seller_ids"])}
        loi = []
        self.quy_tac = []
        for r in rr:
            p = sp.get(r["ma_sp"])
            if not p:
                loi.append(f"{r['ma_sp']}: không có sản phẩm")
                continue
            op = od.search_read("stock.warehouse.orderpoint", [("product_id", "=", p["id"]), ("location_id", "=", ton)],
                                TRUONG_OP)
            if len(op) != 1:
                loi.append(f"{r['ma_sp']}: {len(op)} quy tắc tồn tại PL/Stock")
                continue
            op = op[0]
            mong = (so(r["min"]), so(r["max"]), so(r["boi_so"]), "manual")
            thuc = (op["product_min_qty"], op["product_max_qty"], op["qty_multiple"], op["trigger"])
            if mong != thuc:
                loi.append(f"{r['ma_sp']}: Min/Max/bội số/trigger {thuc}, mong đợi {mong}")
            ncc = od("product.supplierinfo", "read", p["seller_ids"], fields=["partner_id", "delay"])
            if not ncc or {n["delay"] for n in ncc} != {so(r["lead_time_ngay"], True)}:
                loi.append(f"{r['ma_sp']}: lead time {r['lead_time_ngay']}, seller_ids.delay "
                           f"{sorted({n['delay'] for n in ncc})}")
            if buy not in p["route_ids"]:
                loi.append(f"{r['ma_sp']}: không có route Buy")
            self.quy_tac.append(dict(r=r, op=op, ncc=ncc[0]["partner_id"] if ncc else None))
        kiem(not loi, "; ".join(loi))
        kiem(len(self.quy_tac) == 15, f"{len(self.quy_tac)} quy tắc tồn, cần 15")
        can_dat = [q["r"]["ma_sp"] for q in self.quy_tac if q["op"]["qty_to_order"] > 0]
        print(f"Quy tắc đang cần đặt (Replenishment) trước khi chạy: {', '.join(can_dat) or 'không có'}")

        ct = od("res.users", "read", [od.uid], fields=["company_id"])[0]["company_id"][0]
        duyet = od("res.company", "read", [ct], fields=list(DUYET))[0]
        kiem(all(duyet[k] == v for k, v in DUYET.items()), f"duyệt đơn mua đang {duyet}: chạy setup_purchase.py")
        mk = {}
        for login in (NV_MUA, GIAM_DOC):
            u = od("res.users", "search", [("login", "=", login)])
            kiem(u, f"không có tài khoản {login}: chạy scripts/setup_purchase.py --db {DB_CHINH}")
            mk[login] = secrets.token_urlsafe(16)
            od("res.users", "write", u, {"password": mk[login]})
        self.nv = Odoo(self.url, self.db, NV_MUA, mk[NV_MUA])

        q = min(self.quy_tac, key=lambda q: (so(q["r"]["min"]), q["r"]["ma_sp"]))
        self.r, self.op, self.ncc = q["r"], q["op"], q["ncc"]
        self.sp_id = self.op["product_id"][0]
        self.boi = self.op["qty_multiple"]
        print(f"Chọn {self.op['name']} {self.op['product_id'][1]}: Min {self.op['product_min_qty']:g}, "
              f"Max {self.op['product_max_qty']:g}, bội số {self.boi:g}, NCC {self.ncc[1]}, "
              f"lead time {self.r['lead_time_ngay']} ngày; dự báo {self.op['qty_forecast']:g}")
        return f"15 quy tắc khớp CSV, lead time = seller_ids.delay, route Buy; chọn {self.r['ma_sp']}"

    # ------------------------------------------------------------------ thao tác chung

    def ban(self, so_luong):
        """Admin tạo và xác nhận đơn bán `so_luong` đơn vị. Trả về tên đơn."""
        od = self.od
        kh = od.search_read("res.partner", [("customer_rank", ">", 0), ("parent_id", "=", False)], ["name"],
                            order="id")[0]
        so_id = od("sale.order", "create", {"partner_id": kh["id"], "order_line": [
            (0, 0, {"product_id": self.sp_id, "product_uom_qty": so_luong})]})
        goi(od, "sale.order", "action_confirm", [so_id])
        r = od("sale.order", "read", [so_id], fields=["name", "state"])[0]
        kiem(r["state"] == "sale", f"{r['name']}: {r['state']}, chưa xác nhận được")
        return r["name"]

    # ------------------------------------------------------------------ các bước

    def buoc_1(self):
        op = self.doc_op()
        f0, muc_min = op["qty_forecast"], op["product_min_qty"]
        # Số thùng chẵn, vừa đủ đưa dự báo xuống dưới Min.
        so_luong = (max(f0 - muc_min, 0) // self.boi + 1) * self.boi
        don = self.ban(so_luong)
        op = self.doc_op()
        kiem(op["qty_forecast"] == f0 - so_luong, f"dự báo {op['qty_forecast']:g}, mong đợi {f0 - so_luong:g}")
        kiem(op["qty_forecast"] < muc_min, f"dự báo {op['qty_forecast']:g} chưa dưới Min {muc_min:g}")
        self.don_ban = [don]
        return f"{don} bán {so_luong:g}: dự báo {f0:g} -> {op['qty_forecast']:g} < Min {muc_min:g}"

    def buoc_2(self):
        op = self.doc_op()
        can = op["product_max_qty"] - op["qty_forecast"]
        mong = math.ceil(can / self.boi) * self.boi
        kiem(op["qty_to_order"] == mong, f"qty_to_order {op['qty_to_order']:g}, mong đợi {mong:g} "
                                         f"(Max {op['product_max_qty']:g} - dự báo {op['qty_forecast']:g}, làm tròn lên {self.boi:g})")
        ket_qua = f"Max {op['product_max_qty']:g} - dự báo {op['qty_forecast']:g} = {can:g} -> {op['qty_to_order']:g}"

        # Thêm 1 đơn vị lẻ: số cần không còn chẵn bội số.
        don = self.ban(1)
        self.don_ban.append(don)
        op = self.doc_op()
        can = op["product_max_qty"] - op["qty_forecast"]
        len_ = math.ceil(can / self.boi) * self.boi
        xuong = can - can % self.boi
        print(f"  {don} bán thêm 1: cần {can:g}; làm tròn lên ra {len_:g} (vượt Max), Odoo đặt {op['qty_to_order']:g}")
        kiem(op["qty_to_order"] == xuong, f"số lẻ: qty_to_order {op['qty_to_order']:g}, Odoo 18 làm tròn xuống ra {xuong:g}")
        kiem(op["qty_forecast"] + op["qty_to_order"] >= op["product_min_qty"],
             "làm tròn xuống đưa tồn sau khi đặt xuống dưới Min")
        self.can_dat = op["qty_to_order"]
        return f"{ket_qua}; {don} thêm 1 lẻ: cần {can:g}, Odoo đặt {xuong:g} (tròn xuống, không vượt Max)"

    def buoc_3(self):
        od, nv = self.od, self.nv
        truoc = set(od("purchase.order", "search", []))
        # Màn hình Replenishment của NV mua hàng: đọc được quy tắc và số cần đặt.
        op = self.doc_op(nv)
        kiem(op["qty_to_order"] == self.can_dat, f"{NV_MUA} thấy {op['qty_to_order']:g}, cần {self.can_dat:g}")
        goi(nv, "stock.warehouse.orderpoint", "action_replenish", [self.op["id"]])
        moi = od.search_read("purchase.order", [("id", "not in", list(truoc))],
                             ["name", "state", "partner_id", "origin", "order_line"])
        kiem(len(moi) == 1, f"{len(moi)} đơn mua mới, cần 1")
        po = moi[0]
        kiem(po["state"] == "draft", f"{po['name']}: {po['state']}, cần RFQ nháp")
        kiem(po["partner_id"][0] == self.ncc[0], f"{po['name']}: NCC {po['partner_id'][1]}, cần {self.ncc[1]}")
        dong = od("purchase.order.line", "read", po["order_line"], fields=["product_id", "product_qty"])
        kiem(len(dong) == 1 and dong[0]["product_id"][0] == self.sp_id and dong[0]["product_qty"] == self.can_dat,
             f"{po['name']}: dòng {[(d['product_id'][1], d['product_qty']) for d in dong]}, cần {self.can_dat:g}")
        op = self.doc_op()
        kiem(op["qty_to_order"] == 0, f"sau khi tạo RFQ quy tắc vẫn cần đặt {op['qty_to_order']:g}")
        self.po = po
        return f"{po['name']} nháp, {po['partner_id'][1]}, {self.can_dat:g} (nguồn {po['origin']}); quy tắc còn cần 0"

    def buoc_4(self):
        goi(self.nv, "purchase.order", "button_confirm", [self.po["id"]])
        r = self.od("purchase.order", "read", [self.po["id"]], fields=["name", "state", "picking_ids"])[0]
        kiem(r["state"] == "to approve", f"{r['name']}: {r['state']}, cần to approve")
        kiem(not r["picking_ids"], f"{r['name']} chưa duyệt đã có phiếu nhập")
        return f"{r['name']}: to approve, chờ {GIAM_DOC} duyệt"

    def chay(self, bang, thieu_nguon):
        bang.chay(0, self.buoc_0, thieu_nguon)
        for so_buoc in range(1, 5):
            bang.chay(so_buoc, getattr(self, f"buoc_{so_buoc}"))


def module_thieu(url, db, password):
    od = Odoo(url, db, "admin", password)
    co = {m["name"]: m["state"] for m in od.search_read("ir.module.module", [("name", "in", MODULES)], ["name", "state"])}
    return [m for m in MODULES if co.get(m) != "installed"]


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
    thieu = module_thieu(url, args.src, os.environ["ODOO_PASSWORD"])
    ql.xoa(args.db)
    ql.nhan_ban(args.src, args.db)
    print(f"Đã nhân bản {args.src} thành {args.db}")
    bang = Bang()
    try:
        Reorder(ket_noi(url, args.db), url, args.db).chay(bang, thieu)
    finally:
        bang.in_ra()
        if args.keep:
            print(f"\nGiữ database {args.db}")
        else:
            ql.xoa(args.db)
            print(f"\nĐã xóa {args.db}")
    print("PASS: quy tắc tồn ra đúng số cần đặt, NV mua hàng tạo RFQ đúng NCC, RFQ chờ Giám đốc duyệt")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        sys.exit(f"FAIL: {e}")
    except xmlrpc.client.Fault as e:
        sys.exit(f"Lỗi từ Odoo: {check_o2c.loi_odoo(e)}")
    except (ConnectionError, OSError) as e:
        sys.exit(f"Không kết nối được Odoo: {e}. Kiểm tra docker compose ps và --url")
