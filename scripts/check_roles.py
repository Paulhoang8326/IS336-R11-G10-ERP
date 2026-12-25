#!/usr/bin/env python3
"""Đăng nhập thử từng vai trò trên bản nhân bản: việc của mình làm được, việc ngoài quyền bị chặn.

Nhân bản pl_moc thành pl_roles_check, đặt mật khẩu ngẫu nhiên tạm (chỉ trên bản nhân bản) cho ke_toan, thu_kho,
dieu_phoi và may_quet_kho, xác nhận các đơn bán của ngày mốc để có phiếu xuất Ready (như check_route.py), rồi gọi
XML-RPC bằng chính tài khoản đó:

- dieu_phoi: lập kế hoạch giao hàng, lập tuyến, xác nhận (tạo Batch Transfer); tạo và xóa kế hoạch nháp.
  Bị chặn: tạo hóa đơn, tạo đơn mua.
  Hoàn tất một phiếu giao khách đã xếp chuyến và cả lô phiếu của một chuyến (phiếu thiếu hàng thì chọn Create
  Backorder như người dùng).
- thu_kho: đọc kế hoạch, chuyến, điểm giao.
  Bị chặn: Validate phiếu giao khách và cả lô phiếu; tạo, sửa, lập tuyến kế hoạch; xóa chuyến; tạo hóa đơn; xem nhật
  ký. Quyền soạn hàng, nhận hàng, kiểm kê do check_warehouse_flow.py kiểm.
- may_quet_kho (nếu có): đọc kế hoạch. Bị chặn: tạo kế hoạch.
- ke_toan: lập hóa đơn từ đơn đã giao, ghi nhận thanh toán, mở báo cáo tuổi nợ (Aged Partner Balance).
  Bị chặn: hoàn tất phiếu kho, tạo kế hoạch giao hàng, duyệt đơn mua (đơn đứng ở To Approve), duyệt công nợ.

Xong thì xóa bản nhân bản trừ khi có --keep. Sai điều nào thì in FAIL, mã thoát khác 0.

    python scripts/check_roles.py
    python scripts/check_roles.py --src pl_moc_new --keep

Mật khẩu như scripts/seminar3: admin lấy từ ODOO_PASSWORD, master từ ODOO_MASTER_PASSWORD hoặc config/odoo.conf.
Mật khẩu tạm của các vai trò không được in ra.
"""

import argparse
import datetime as dt
import getpass
import os
import secrets
import sys
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

import check_route  # noqa: E402
import setup_roles  # noqa: E402
from bao_cao import PhienWeb, chu, tuoi_no_html  # noqa: E402
from chung import DB_CHINH, URL, Odoo, QuanLyDb, goi, ket_noi, kiem  # noqa: E402
from seed_import import doc_csv  # noqa: E402

DB_CHECK = "pl_roles_check"
SEED = ROOT / "seed" / "demo"
MAY_QUET = "may_quet_kho"


def loi(e):
    dong = [d for d in e.faultString.strip().splitlines() if d.strip()]
    return dong[-1] if dong else e.faultString


def hoan_tat(od, model, method, ids):
    """Bấm Validate như người dùng: phiếu thiếu hàng thì Odoo hỏi tạo backorder, chọn Create Backorder."""
    res = goi(od, model, method, ids)
    if isinstance(res, dict) and res.get("res_model") == "stock.backorder.confirmation":
        ctx = res["context"]
        wiz = od("stock.backorder.confirmation", "create", {}, context=ctx)
        res = goi(od, "stock.backorder.confirmation", "process", [wiz], context=ctx)
    kiem(not isinstance(res, dict) or not res.get("res_model"), f"Odoo mở wizard {res}")


class KetQua:
    def __init__(self):
        self.dong = []

    def duoc(self, vai, viec, ham):
        """Việc trong quyền: phải chạy không lỗi và ham trả về mô tả (chuỗi)."""
        try:
            ct = ham()
            self.dong.append((vai, viec, "làm được", "làm được", ct or ""))
        except (xmlrpc.client.Fault, AssertionError) as e:
            self.dong.append((vai, viec, "làm được", "LỖI", loi(e) if isinstance(e, xmlrpc.client.Fault) else str(e)))

    def chan(self, vai, viec, ham, kiem_sau=None):
        """Việc ngoài quyền: phải bị Odoo từ chối (AccessError, UserError về quyền), hoặc gọi xong mà kiem_sau()
        cho thấy không có gì thay đổi (trả về mô tả). Không bị chặn thì FAIL."""
        try:
            ham()
        except xmlrpc.client.Fault as e:
            self.dong.append((vai, viec, "bị chặn", "bị chặn", loi(e)[:110]))
            return
        ct = kiem_sau() if kiem_sau else None
        self.dong.append((vai, viec, "bị chặn", "bị chặn" if ct else "KHÔNG BỊ CHẶN", ct or ""))

    def in_ra(self):
        print("\n| Vai trò | Việc | Mong đợi | Thực tế | Kết quả | Ghi chú |")
        print("| --- | --- | --- | --- | --- | --- |")
        for vai, viec, mong, thuc, ct in self.dong:
            print(f"| {vai} | {viec} | {mong} | {thuc} | {'PASS' if mong == thuc else 'FAIL'} | {ct} |")
        hong = sum(mong != thuc for _, _, mong, thuc, _ in self.dong)
        return hong


class Roles:
    def __init__(self, od, url, db, ngay_moc):
        self.od, self.url, self.db, self.ngay_moc = od, url, db, ngay_moc
        self.u = {}
        self.kq = KetQua()

    # ------------------------------------------------------------------ chuẩn bị

    def chuan_bi(self):
        od = self.od
        nhom = od.search_read("ir.model.data", [("module", "=", "pl_delivery_route"),
                                                ("name", "=", "group_delivery_dispatcher")], ["res_id"])
        if not nhom:
            m = od.search_read("ir.module.module", [("name", "=", "pl_delivery_route")], ["id"])
            goi(od, "ir.module.module", "button_immediate_upgrade", [m[0]["id"]])
            print("Đã cập nhật pl_delivery_route (database nguồn chưa có nhóm Điều phối giao hàng)")
        for login in setup_roles.TAI_KHOAN:
            print(setup_roles.tai_khoan(od, self.url, self.db, login).split(";")[0])
        logins = list(setup_roles.TAI_KHOAN)
        if od.search_read("res.users", [("login", "=", MAY_QUET)], ["id"]):
            logins.append(MAY_QUET)
        for login in logins:
            mk = secrets.token_urlsafe(16)
            uid = od.search_read("res.users", [("login", "=", login)], ["id"])[0]["id"]
            od("res.users", "write", [uid], {"password": mk})
            self.u[login] = Odoo(self.url, self.db, login, mk)
            if login == setup_roles.KE_TOAN:
                self.mk_ke_toan = mk
        so_don = sorted({r["so_don"] for r in doc_csv(SEED / "don_ban.csv")})
        self.ready = check_route.chuan_bi_don(od, self.ngay_moc, so_don)
        self.kho = od.search_read("stock.warehouse", [("code", "=", "PL")], ["id"])[0]["id"]

    # ------------------------------------------------------------------ vai trò

    def dieu_phoi(self):
        dp, kq, vai = self.u[setup_roles.DIEU_PHOI], self.kq, "dieu_phoi"

        def lap_ke_hoach():
            plan = dp("pl.delivery.plan", "create", {"date": self.ngay_moc.isoformat(), "warehouse_id": self.kho})
            goi(dp, "pl.delivery.plan", "action_compute_routes", [plan])
            goi(dp, "pl.delivery.plan", "action_confirm", [plan])
            p = dp("pl.delivery.plan", "read", [plan], fields=["name", "state", "trip_ids"])[0]
            kiem(p["state"] == "confirmed", f"{p['name']} đang {p['state']}")
            trips = dp("pl.delivery.trip", "read", p["trip_ids"], fields=["batch_id", "stop_ids"])
            kiem(len(trips) >= 3 and all(t["batch_id"] for t in trips), f"cần >= 3 chuyến đều có batch: {trips}")
            self.plan, self.trips = p, trips
            return f"{p['name']}: {len(trips)} chuyến, {len(trips)} Batch Transfer"

        kq.duoc(vai, "Lập kế hoạch, lập tuyến, xác nhận", lap_ke_hoach)

        def tao_xoa_nhap():
            plan = dp("pl.delivery.plan", "create", {"date": (self.ngay_moc + dt.timedelta(days=1)).isoformat(),
                                                     "warehouse_id": self.kho, "max_stops": 20})
            dp("pl.delivery.plan", "write", [plan], {"max_stops": 22})
            self.plan_nhap = dp("pl.delivery.plan", "create", {
                "date": (self.ngay_moc + dt.timedelta(days=2)).isoformat(), "warehouse_id": self.kho})
            goi(dp, "pl.delivery.plan", "unlink", [plan])
            return "tạo, sửa, xóa kế hoạch nháp"

        kq.duoc(vai, "Tạo, sửa, xóa kế hoạch nháp", tao_xoa_nhap)
        kq.chan(vai, "Tạo hóa đơn bán", lambda: dp("account.move", "create", {"move_type": "out_invoice"}))
        ncc = self.od.search_read("res.partner", [("ref", "=", "NCC01")], ["id"])[0]["id"]
        kq.chan(vai, "Tạo đơn mua", lambda: dp("purchase.order", "create", {"partner_id": ncc}))

    def thu_kho(self):
        tk, kq, vai = self.u[setup_roles.THU_KHO], self.kq, "thu_kho"

        def doc():
            p = tk("pl.delivery.plan", "read", [self.plan["id"]], fields=["name", "state", "trip_ids"])[0]
            t = tk("pl.delivery.trip", "read", p["trip_ids"], fields=["vehicle_id", "stop_ids", "maps_url"])
            s = tk("pl.delivery.stop", "read", t[0]["stop_ids"], fields=["partner_id", "picking_ids"])
            return f"{p['name']}: {len(t)} chuyến, chuyến đầu {len(s)} điểm"

        kq.duoc(vai, "Đọc kế hoạch, chuyến, điểm giao", doc)
        kq.chan(vai, "Tạo kế hoạch", lambda: tk("pl.delivery.plan", "create", {
            "date": self.ngay_moc.isoformat(), "warehouse_id": self.kho}))
        kq.chan(vai, "Sửa kế hoạch nháp", lambda: tk("pl.delivery.plan", "write", [self.plan_nhap], {"max_stops": 5}))
        kq.chan(vai, "Bấm Lập tuyến", lambda: goi(tk, "pl.delivery.plan", "action_compute_routes", [self.plan_nhap]))
        kq.chan(vai, "Xóa chuyến", lambda: tk("pl.delivery.trip", "unlink", [self.trips[-1]["id"]]))

        stop = tk("pl.delivery.stop", "read", self.trips[0]["stop_ids"][:1], fields=["picking_ids"])[0]
        self.phieu_giao = stop["picking_ids"][0]

        dp = self.u[setup_roles.DIEU_PHOI]
        kq.chan(vai, "Validate phiếu giao khách", lambda: hoan_tat(tk, "stock.picking", "button_validate", [self.phieu_giao]))
        kq.chan(vai, "Validate cả lô phiếu (Batch)", lambda: hoan_tat(tk, "stock.picking.batch", "action_done",
                                                                     [self.trips[1]["batch_id"][0]]))

        def xong_phieu():
            hoan_tat(dp, "stock.picking", "button_validate", [self.phieu_giao])
            p = dp("stock.picking", "read", [self.phieu_giao], fields=["name", "state", "pl_trip_id"])[0]
            kiem(p["state"] == "done", f"{p['name']} đang {p['state']}")
            return f"{p['name']} done, chuyến {p['pl_trip_id'][1]}"

        kq.duoc("dieu_phoi", "Hoàn tất phiếu giao khách đã xếp chuyến", xong_phieu)

        def xong_lo():
            batch = self.trips[1]["batch_id"][0]
            hoan_tat(dp, "stock.picking.batch", "action_done", [batch])
            b = dp("stock.picking.batch", "read", [batch], fields=["name", "state", "picking_ids"])[0]
            kiem(b["state"] == "done", f"{b['name']} đang {b['state']}")
            return f"{b['name']} done, {len(b['picking_ids'])} phiếu"

        kq.duoc("dieu_phoi", "Hoàn tất cả lô phiếu (Batch) của một chuyến", xong_lo)
        kq.chan(vai, "Tạo hóa đơn bán", lambda: tk("account.move", "create", {"move_type": "out_invoice"}))
        kq.chan(vai, "Xem nhật ký thay đổi", lambda: tk("auditlog.log", "search_read", [], fields=["id"], limit=1))

    def may_quet(self):
        if MAY_QUET not in self.u:
            print(f"Không có {MAY_QUET}, bỏ qua")
            return
        mq, kq, vai = self.u[MAY_QUET], self.kq, MAY_QUET
        kq.duoc(vai, "Đọc kế hoạch", lambda: mq("pl.delivery.plan", "read", [self.plan["id"]], fields=["name"])[0]["name"])
        kq.chan(vai, "Tạo kế hoạch", lambda: mq("pl.delivery.plan", "create", {
            "date": self.ngay_moc.isoformat(), "warehouse_id": self.kho}))

    def ke_toan(self):
        kt, kq, vai = self.u[setup_roles.KE_TOAN], self.kq, "ke_toan"
        so = self.od("stock.picking", "read", [self.phieu_giao], fields=["sale_id"])[0]["sale_id"][0]
        self.hoa_don = None

        def lap_hoa_don():
            ctx = {"active_model": "sale.order", "active_ids": [so], "active_id": so}
            wiz = kt("sale.advance.payment.inv", "create", {"advance_payment_method": "delivered"}, context=ctx)
            goi(kt, "sale.advance.payment.inv", "create_invoices", [wiz], context=ctx)
            hd = kt("sale.order", "read", [so], fields=["invoice_ids"])[0]["invoice_ids"]
            kiem(hd, "đơn chưa có hóa đơn")
            goi(kt, "account.move", "action_post", hd[:1])
            self.hoa_don = kt("account.move", "read", hd[:1], fields=["name", "state", "amount_total"])[0]
            kiem(self.hoa_don["state"] == "posted", f"{self.hoa_don['name']} đang {self.hoa_don['state']}")
            return f"{self.hoa_don['name']} {self.hoa_don['amount_total']:,.0f} đ posted"

        kq.duoc(vai, "Lập và post hóa đơn từ đơn đã giao", lap_hoa_don)

        def thanh_toan():
            kiem(self.hoa_don, "chưa có hóa đơn")
            ctx = {"active_model": "account.move", "active_ids": [self.hoa_don["id"]]}
            wiz = kt("account.payment.register", "create", {}, context=ctx)
            goi(kt, "account.payment.register", "action_create_payments", [wiz], context=ctx)
            hd = kt("account.move", "read", [self.hoa_don["id"]], fields=["payment_state"])[0]
            kiem(hd["payment_state"] in ("paid", "in_payment"), f"payment_state {hd['payment_state']}")
            return f"{self.hoa_don['name']}: {hd['payment_state']}"

        kq.duoc(vai, "Ghi nhận thanh toán", thanh_toan)

        def tuoi_no():
            phien = PhienWeb(self.url, self.db, setup_roles.KE_TOAN, self.mk_ke_toan)
            t = chu(tuoi_no_html(phien, dt.date.today()))
            kiem("Aged Partner Balance" in t, "HTML không phải báo cáo tuổi nợ")
            return "HTML Aged Partner Balance"

        kq.duoc(vai, "Mở báo cáo tuổi nợ", tuoi_no)

        con = sorted(self.ready - set(self.od("stock.picking", "search", [("state", "=", "done")])))
        kq.chan(vai, "Hoàn tất phiếu kho", lambda: goi(kt, "stock.picking", "button_validate", con[:1]),
                lambda: "phiếu vẫn Ready" if self.od("stock.picking", "read", con[:1], fields=["state"])[0][
                    "state"] != "done" else None)
        kq.chan(vai, "Tạo kế hoạch giao hàng", lambda: kt("pl.delivery.plan", "create", {
            "date": self.ngay_moc.isoformat(), "warehouse_id": self.kho}))

        ncc = self.od.search_read("res.partner", [("ref", "=", "NCC01")], ["id"])[0]["id"]
        sp = self.od.search_read("product.product", [("default_code", "=like", "NCC01-%")], ["id"], order="default_code")[0]["id"]
        po = kt("purchase.order", "create", {"partner_id": ncc, "order_line": [(0, 0, {"product_id": sp,
                                                                                       "product_qty": 1})]})
        goi(kt, "purchase.order", "button_confirm", [po])
        kq.chan(vai, "Duyệt đơn mua", lambda: goi(kt, "purchase.order", "button_approve", [po]),
                lambda: "đơn vẫn To Approve" if kt("purchase.order", "read", [po], fields=["state"])[0][
                    "state"] == "to approve" else None)

        kh = self.od.search_read("res.partner", [("ref", "=", "KH0001")], ["id"])[0]["id"]
        bg = self.od("sale.order", "create", {"partner_id": kh, "order_line": [(0, 0, {"product_id": sp,
                                                                                        "product_uom_qty": 1})]})
        kq.chan(vai, "Duyệt công nợ", lambda: goi(kt, "sale.order", "action_pl_credit_approve", [bg]))

    def chay(self):
        self.chuan_bi()
        self.dieu_phoi()
        self.thu_kho()
        self.may_quet()
        self.ke_toan()
        return self.kq.in_ra()


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--src", default=DB_CHINH)
    p.add_argument("--db", default=DB_CHECK)
    p.add_argument("--keep", action="store_true", help="không xóa database check")
    args = p.parse_args()
    kiem(args.db not in (args.src, DB_CHINH), f"--db phải khác --src và {DB_CHINH}")

    ngay_moc = dt.date.fromisoformat(doc_csv(SEED / "don_ban.csv")[0]["ngay"])
    url = args.url.rstrip("/")
    ql = QuanLyDb(url)
    if not os.environ.get("ODOO_PASSWORD"):
        os.environ["ODOO_PASSWORD"] = getpass.getpass("Mật khẩu Odoo của admin: ")
    ql.xoa(args.db)
    ql.nhan_ban(args.src, args.db)
    print(f"Đã nhân bản {args.src} thành {args.db}")
    try:
        hong = Roles(ket_noi(url, args.db), url, args.db, ngay_moc).chay()
    finally:
        if args.keep:
            print(f"\nGiữ database {args.db}")
        else:
            ql.xoa(args.db)
            print(f"\nĐã xóa {args.db}")
    if hong:
        sys.exit(f"FAIL: {hong} điều sai")
    print("PASS: mỗi vai trò làm được việc của mình, việc ngoài quyền bị chặn")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        sys.exit(f"FAIL: {e}")
    except xmlrpc.client.Fault as e:
        sys.exit(f"Lỗi từ Odoo: {loi(e)}")
    except (ConnectionError, OSError) as e:
        sys.exit(f"Không kết nối được Odoo: {e}. Kiểm tra docker compose ps và --url")
