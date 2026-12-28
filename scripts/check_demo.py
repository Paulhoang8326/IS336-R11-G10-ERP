#!/usr/bin/env python3
"""Chạy tự động cả 13 bước của buổi demo (docs/demo_script.md) trên bản sao tạm, kiểm từng kết quả, rồi xóa bản sao.

Nhân bản pl_demo_clean (scripts/make_demo_db.py) thành pl_demo_verify. Trên bản sao, admin đặt mật khẩu ngẫu
nhiên cho các tài khoản demo, rồi mỗi bước chạy bằng đúng tài khoản của vai trò đó qua XML-RPC (riêng máy quét
gọi API của trang /scan, khách đặt hàng qua API của portal):

A. Mua hàng: 1 NV mua hàng tạo RFQ từ quy tắc Min/Max, Confirm; 2 Giám đốc duyệt; 3 Thủ kho nhận hàng bằng /scan
   (ô cất → sản phẩm → lô mới), hàng vào ô kệ theo quy tắc cất hàng; 4 Kế toán lập hóa đơn NCC theo số nhận, trả
   đủ từ sổ Bank.
B. Bán hàng: 5 khách sạn đặt trên portal, NVKD xác nhận (bỏ qua nếu portal không chạy được); 6 NVKD tạo và xác
   nhận đơn minimart; 7 đơn vượt hạn mức bị giữ, Quản lý bán hàng duyệt.
C. Kho - vận: 8 FEFO theo hạn dùng tối thiểu của khách; 9 lập tuyến cho ngày giao, 4 xe, link Google Maps;
   10 phiếu xếp hàng, ô nguồn, soạn hàng bằng /scan; 11 giao hàng, phiếu tạp hóa thiếu hàng có backorder.
D. Thu tiền: 12 hóa đơn theo số giao; 13 tạp hóa trả tiền mặt, minimart ghi công nợ theo hạn thanh toán.

Mỗi điều kiểm có mã (1a, 1b, ...) in ra cuối bảng; docs/demo_script.md đối chiếu "KẾT QUẢ PHẢI THẤY" với các mã này.
Sai điều nào thì in FAIL, mã thoát khác 0; bản sao vẫn bị xóa, trừ khi có --keep.

    python scripts/check_demo.py                  # nhân bản pl_demo_clean
    python scripts/check_demo.py --src pl_demo    # kiểm chính database đang dùng để demo (chỉ đọc nó)
    python scripts/check_demo.py --skip-portal    # bỏ qua bước 5
    python scripts/check_demo.py --keep           # giữ pl_demo_verify để xem trên giao diện

Mật khẩu như scripts/seminar3: admin lấy từ ODOO_PASSWORD, master từ ODOO_MASTER_PASSWORD hoặc config/odoo.conf.
"""

import argparse
import datetime as dt
import getpass
import http.cookiejar
import json
import os
import re
import secrets
import shutil
import sys
import urllib.parse
import urllib.request
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

import check_o2c  # noqa: E402
import check_portal  # noqa: E402
from check_scan_mobile import MayQuet  # noqa: E402
from chung import URL, Odoo, QuanLyDb, goi, ket_noi  # noqa: E402
from make_demo_db import (DB_CAM, DB_CLEAN, DIEU_PHOI, KE_TOAN, MAY_QUET, THAM_SO, THU_KHO,  # noqa: E402
                          con_pct, dt_odoo)
from portal_spike import OdooLoi, doc_env  # noqa: E402
from setup_purchase import GIAM_DOC, NV_MUA  # noqa: E402
from setup_sales import NV_KINH_DOANH, QL_BAN_HANG  # noqa: E402

DB_VERIFY = "pl_demo_verify"
KHO_LAT_LNG = "origin=10.027424%2C105.746699"  # Kho Phan Lâm, Nguyễn Văn Cừ nối dài
LOGINS = [NV_MUA, GIAM_DOC, MAY_QUET, KE_TOAN, NV_KINH_DOANH, QL_BAN_HANG, DIEU_PHOI, THU_KHO]


class Bang(check_o2c.Bang):
    BUOC = ["Chuẩn bị bản sao", "NV mua hàng: Min/Max sinh RFQ", "Giám đốc duyệt PO",
            "Thủ kho nhận hàng: lô, HSD, ô kệ", "Kế toán: hóa đơn NCC, trả tiền", "Khách đặt portal, NVKD duyệt",
            "NVKD: đơn minimart", "Vượt hạn mức: giữ, QL duyệt", "FEFO theo khách", "Lập tuyến 4 xe, Maps",
            "Phiếu xếp hàng, ô nguồn, soạn hàng", "Giao hàng, thiếu → backorder", "Hóa đơn theo số giao",
            "Thu tiền mặt, ghi công nợ"]

    def chay(self, so, ham, *args):
        print(f"\n=== Bước {so}. {self.BUOC[so]}")
        try:
            kq = ham(*args)
        except AssertionError as e:
            self.dong[so] = ("FAIL", str(e))
            raise
        except (xmlrpc.client.Fault, OdooLoi) as e:
            loi = check_o2c.loi_odoo(e).splitlines()[-1] if isinstance(e, xmlrpc.client.Fault) else str(e)
            self.dong[so] = ("FAIL", "lỗi Odoo: " + loi)
            raise
        if isinstance(kq, tuple) and kq[0] == "SKIP":
            self.dong[so] = ("SKIP", kq[1])
            print(f"SKIP: {kq[1]}")
        else:
            self.dong[so] = ("PASS", kq)


class PhienWeb(MayQuet):
    """Trình duyệt của một nhân viên (đăng nhập form /web/login), để tải PDF như bấm Print."""

    def dang_nhap_nguoi(self, login, mat_khau):
        trang = self.mo.open(f"{self.url}/web/login?db={urllib.parse.quote(self.db)}").read().decode()
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', trang).group(1)
        self.mo.open(f"{self.url}/web/login", urllib.parse.urlencode(
            {"csrf_token": csrf, "db": self.db, "login": login, "password": mat_khau}).encode()).read()

    def tai(self, duong):
        with self.mo.open(f"{self.url}{duong}") as r:
            return r.headers.get("Content-Type", ""), r.read()


class Demo:
    def __init__(self, od, url, db, bo_portal):
        self.od, self.url, self.db, self.bo_portal = od, url, db, bo_portal
        self.hom_nay = dt.date.today()
        self.da_kiem = []          # (mã, nội dung) theo thứ tự đã PASS
        self.phieu = {}            # vai trò khách -> id phiếu xuất
        self.don = {}              # vai trò khách -> id đơn bán
        self.ngay_portal = None

    # ------------------------------------------------------------------ tiện ích

    def ok(self, ma, dung, noi_dung, loi=""):
        """Một điều kiểm có mã: sai thì dừng với mã đó; đúng thì ghi lại để in bảng đối chiếu."""
        if not dung:
            raise AssertionError(f"[{ma}] {noi_dung}: {loi}")
        self.da_kiem.append((ma, noi_dung))
        print(f"  [{ma}] OK  {noi_dung}")

    def doc(self, model, ids, truong, od=None):
        return (od or self.od)(model, "read", ids if isinstance(ids, list) else [ids], fields=truong)

    def sp(self, khoa):
        return self.kb["san_pham"][khoa]

    def kh(self, khoa):
        return self.kb["khach"][khoa]

    def so_theo_ten(self, ten):
        r = self.od.search_read("sale.order", [("name", "=", ten)], ["id"])
        self.ok("0", len(r) == 1, f"có báo giá {ten}", "không thấy")
        return r[0]["id"]

    def phieu_cua(self, so_id):
        p = self.od.search_read("stock.picking", [("sale_id", "=", so_id), ("picking_type_code", "=", "outgoing"),
                                                  ("backorder_id", "=", False)], ["name", "state"])
        return p[0] if len(p) == 1 else None

    def dong_giu(self, pick_id):
        """Dòng giữ hàng: [{sp, lo, han, sl, o, o_id, date}]."""
        mls = self.od.search_read("stock.move.line", [("picking_id", "=", pick_id)],
                                  ["product_id", "lot_id", "quantity", "location_id", "move_id"])
        lot = {l["id"]: l for l in self.od("stock.lot", "read", [m["lot_id"][0] for m in mls if m["lot_id"]],
                                           fields=["name", "expiration_date"])}
        ngay = {m["id"]: m["date"] for m in self.od("stock.move", "read", [m["move_id"][0] for m in mls],
                                                     fields=["date"])}
        return [dict(sp=m["product_id"][0], lo=lot[m["lot_id"][0]]["name"], han=lot[m["lot_id"][0]]["expiration_date"],
                     sl=m["quantity"], o=m["location_id"][1], o_id=m["location_id"][0], date=ngay[m["move_id"][0]])
                for m in mls]

    def han_san_pham(self, sp_id):
        return self.doc("product.product", sp_id, ["expiration_time"])[0]["expiration_time"]

    def kiem_han_khach(self, ma, pick_id, pct, ten):
        thap = 1000.0
        for d in self.dong_giu(pick_id):
            c = con_pct(d["han"], dt_odoo(d["date"]), self.han_san_pham(d["sp"]))
            thap = min(thap, c)
            print(f"    giữ lô {d['lo']} ở {d['o']}, {d['sl']:g}, còn {c:.1f}% lúc giao")
        self.ok(ma, thap >= pct, f"{ten}: mọi lô giữ còn ≥ {pct}% hạn dùng lúc giao", f"thấp nhất {thap:.1f}%")

    def validate(self, od, pick_id, backorder):
        """Validate như bấm nút (mọi dòng đã giữ coi như đã lấy); giao thiếu thì trả lời hộp thoại backorder."""
        moves = od.search_read("stock.move", [("picking_id", "=", pick_id)], ["id"])
        od("stock.move", "write", [m["id"] for m in moves], {"picked": True})
        kq = goi(od, "stock.picking", "button_validate", [pick_id])
        hoi = isinstance(kq, dict) and kq.get("res_model") == "stock.backorder.confirmation"
        if hoi:
            ctx = kq.get("context", {})
            wiz = od("stock.backorder.confirmation", "create", {"pick_ids": [(4, pick_id)]}, context=ctx)
            goi(od, "stock.backorder.confirmation", "process" if backorder else "process_cancel_backorder", [wiz],
                context=ctx)
        return hoi

    # ------------------------------------------------------------------ bước 0

    def buoc_0(self):
        od = self.od
        raw = od.search_read("ir.config_parameter", [("key", "=", THAM_SO)], ["value"])
        self.ok("0", raw, f"có tham số {THAM_SO} (database tạo bằng make_demo_db.py)", "không có")
        self.kb = json.loads(raw[0]["value"])
        self.mk = {}
        for login in LOGINS:
            u = od("res.users", "search", [("login", "=", login), ("active", "=", True)])
            self.ok("0", u, f"có tài khoản {login}", "không có")
            self.mk[login] = secrets.token_urlsafe(16)
            od("res.users", "write", u, {"password": self.mk[login]})
        self.u = {login: Odoo(self.url, self.db, login, self.mk[login]) for login in LOGINS if login != MAY_QUET}
        self.may = MayQuet(self.url, self.db)
        self.ok("0", self.may.dang_nhap(self.mk[MAY_QUET]) == "/scan", f"{MAY_QUET} đăng nhập vào thẳng /scan")
        print(f"  Kịch bản tạo ngày {self.kb['ngay_chay']}, ngày giao {self.kb['ngay_giao']}; hôm nay {self.hom_nay}")
        return f"kịch bản {self.kb['ngay_chay']}, {len(LOGINS)} tài khoản đăng nhập được"

    # ------------------------------------------------------------------ A. mua hàng

    def buoc_1(self):
        od, nv = self.od, self.u[NV_MUA]
        sp = self.sp("mua")
        op = od.search_read("stock.warehouse.orderpoint", [("product_id", "=", sp["id"])], ["id"])[0]["id"]
        r = self.doc("stock.warehouse.orderpoint", op, ["product_min_qty", "product_max_qty", "qty_forecast",
                                                        "qty_to_order", "qty_multiple"], od=nv)[0]
        self.can = r["qty_to_order"]
        self.ok("1a", r["qty_forecast"] < r["product_min_qty"] and self.can > 0,
                f"Replenishment: {sp['ma']} dự báo {r['qty_forecast']:g} < Min {r['product_min_qty']:g}, "
                f"cần đặt {self.can:g} ({self.can / sp['n']:g} thùng)")
        truoc = set(od("purchase.order", "search", []))
        goi(nv, "stock.warehouse.orderpoint", "action_replenish", [op])
        moi = od.search_read("purchase.order", [("id", "not in", list(truoc))], ["name", "state", "partner_id",
                                                                                   "order_line"])
        dong = self.doc("purchase.order.line", moi[0]["order_line"], ["product_id", "product_qty"]) if moi else []
        con = self.doc("stock.warehouse.orderpoint", op, ["qty_to_order"])[0]["qty_to_order"]
        self.ok("1b", len(moi) == 1 and moi[0]["state"] == "draft" and moi[0]["partner_id"][1] == "Wilmar"
                and len(dong) == 1 and dong[0]["product_qty"] == self.can and con == 0,
                f"Order Once: 1 RFQ nháp {moi[0]['name'] if moi else ''} của Wilmar, {self.can:g}; quy tắc còn cần 0",
                f"{moi} {dong} còn {con}")
        self.po = moi[0]["id"]
        goi(nv, "purchase.order", "button_confirm", [self.po])
        r = self.doc("purchase.order", self.po, ["name", "state", "picking_ids"])[0]
        self.ok("1c", r["state"] == "to approve" and not r["picking_ids"],
                f"NV mua hàng Confirm Order: {r['name']} chờ duyệt (To Approve), chưa có phiếu nhập", r["state"])
        self.po_ten = r["name"]
        return f"{r['name']} {self.can / sp['n']:g} thùng {sp['ma']}, to approve"

    def buoc_2(self):
        goi(self.u[GIAM_DOC], "purchase.order", "button_approve", [self.po])
        r = self.doc("purchase.order", self.po, ["name", "state", "picking_ids"])[0]
        p = self.doc("stock.picking", r["picking_ids"], ["name", "state", "scheduled_date"]) if r["picking_ids"] else []
        self.ok("2a", r["state"] == "purchase" and len(p) == 1 and p[0]["state"] == "assigned",
                f"Giám đốc Approve: {r['name']} Purchase Order, 1 phiếu nhập {p[0]['name'] if p else ''} Ready",
                f"{r['state']} {p}")
        self.nhap = p[0]
        return f"{r['name']} purchase, {p[0]['name']}"

    def buoc_3(self):
        od, may, sp = self.od, self.may, self.sp("mua")
        ml = od.search_read("stock.move.line", [("picking_id", "=", self.nhap["id"])], ["location_dest_id"])
        o = self.doc("stock.location", ml[0]["location_dest_id"][0], ["name", "barcode", "complete_name"])[0]
        day = od.search_read("stock.location", [("barcode", "=", "PL-A")], ["id"])[0]["id"]
        trong_day = od("stock.location", "search", [("id", "child_of", day), ("id", "!=", day)])
        self.ok("3a", o["id"] in trong_day, f"quy tắc cất hàng gợi ý ô {o['name']} (dãy A - Wilmar)", o["complete_name"])
        self.lo_moi = f"L{self.hom_nay:%y%m%d}"
        while od("stock.lot", "search_count", [("name", "=", self.lo_moi), ("product_id", "=", sp["id"])]):
            self.lo_moi += "A"

        ds = may.api("danh_sach", loai="nhap")
        self.ok("3a", any(p["ten"] == self.nhap["name"] for p in ds), f"/scan Nhận hàng có {self.nhap['name']}")
        kq = may.api("mo_phieu", ma=self.nhap["name"])
        man = kq["man_hinh"]

        def quet(ma):
            nonlocal man
            r = may.api("quet", man_hinh=man, ma=ma)
            man = r.get("man_hinh", man)
            tb = r.get("loi") or r.get("thong_bao", {}).get("noi_dung") or ""
            print(f"    quét {ma:<15} → {tb} | {r.get('buoc', {}).get('cau', '')} {r.get('buoc', {}).get('can', '')}")
            return r

        r = quet(sp["barcode"])
        self.ok("3a", r.get("loi") or r.get("thong_bao", {}).get("loai") == "loi",
                "quét sản phẩm trước ô kệ bị từ chối")
        quet(o["barcode"])
        quet(sp["barcode"])
        r = quet(self.lo_moi)
        self.ok("3b", r["buoc"]["nhap_so_luong"] and r["goi_y_sl"] == self.can,
                f"quét ô {o['barcode']} → sản phẩm → lô mới {self.lo_moi}: nhắc nhập số lượng, gợi ý {self.can:g}",
                f"{r['buoc']} {r.get('goi_y_sl')}")
        self.ok("3b", r["han"] == {"nhap": True}, "lô mới phải nhập HSD in trên bao bì", f"{r['han']}")
        nhan = dt.date.fromisoformat(self.kb["hsd_nhan"])
        r = may.api("so_luong", man_hinh=man, so_luong=self.can, han_dung=nhan.isoformat())
        tt = self.doc("stock.picking", self.nhap["id"], ["state"])[0]["state"]
        self.ok("3b", r.get("xong") == self.nhap["name"] and tt == "done",
                f"nhập đủ {self.can:g}: phiếu {self.nhap['name']} tự hoàn tất (Done)", f"{r} {tt}")
        lo = od.search_read("stock.lot", [("name", "=", self.lo_moi), ("product_id", "=", sp["id"])],
                            ["expiration_date"])
        q = od.search_read("stock.quant", [("lot_id", "=", lo[0]["id"]), ("location_id.usage", "=", "internal")],
                           ["location_id", "quantity"])
        self.ok("3c", len(q) == 1 and q[0]["location_id"][0] == o["id"] and q[0]["quantity"] == self.can,
                f"lô {self.lo_moi} nằm ở ô {o['name']}, {self.can:g}", f"{q}")
        lo = self.doc("stock.lot", lo[0]["id"], ["expiration_date", "removal_date"])[0]
        han = (dt_odoo(lo["expiration_date"]) + dt.timedelta(hours=7)).date()
        self.ok("3d", han == nhan and lo["removal_date"],
                f"lô {self.lo_moi} lưu đúng HSD trên nhãn {nhan:%d/%m/%Y}, có Removal Date cho FEFO", f"{lo}")
        self.o_nhap = o["name"]
        return f"{self.nhap['name']}: {o['barcode']} → {sp['barcode']} → {self.lo_moi} → {self.can:g}; HSD {nhan:%d/%m/%Y}"

    def buoc_4(self):
        od, kt = self.od, self.u[KE_TOAN]
        cu = set(self.doc("purchase.order", self.po, ["invoice_ids"])[0]["invoice_ids"])
        goi(kt, "purchase.order", "action_create_invoice", [self.po])
        moi = sorted(set(self.doc("purchase.order", self.po, ["invoice_ids"])[0]["invoice_ids"]) - cu)
        kt("account.move", "write", moi, {"invoice_date": self.hom_nay.isoformat()})
        goi(kt, "account.move", "action_post", moi)
        hd = self.doc("account.move", moi, ["name", "state", "move_type", "amount_untaxed", "amount_total"])[0]
        dong = od.search_read("account.move.line", [("move_id", "=", moi[0]), ("display_type", "=", "product")],
                              ["quantity", "price_subtotal"])
        pol = od.search_read("purchase.order.line", [("order_id", "=", self.po)], ["qty_received", "price_unit"])[0]
        self.ok("4a", len(moi) == 1 and hd["state"] == "posted" and hd["move_type"] == "in_invoice"
                and dong[0]["quantity"] == pol["qty_received"] == self.can
                and abs(hd["amount_untaxed"] - self.can * pol["price_unit"]) < 1,
                f"Create Bill: {hd['name']} {dong[0]['quantity']:g} = số thực nhận, tiền hàng "
                f"{hd['amount_untaxed']:,.0f} đ", f"{hd} {dong} {pol}")
        bank = od.search_read("account.journal", [("type", "=", "bank")], ["name"], order="id")[0]
        ctx = {"active_model": "account.move", "active_ids": moi}
        wiz = kt("account.payment.register", "create", {"journal_id": bank["id"]}, context=ctx)
        goi(kt, "account.payment.register", "action_create_payments", [wiz], context=ctx)
        r = self.doc("account.move", moi, ["payment_state", "amount_residual"])[0]
        self.ok("4b", r["payment_state"] in ("paid", "in_payment") and r["amount_residual"] == 0,
                f"Register Payment sổ {bank['name']}: {hd['name']} Paid, còn nợ 0", f"{r}")
        return f"{hd['name']} {self.can / self.sp('mua')['n']:g} thùng {hd['amount_total']:,.0f} đ, trả đủ từ {bank['name']}"

    # ------------------------------------------------------------------ B. bán hàng

    def buoc_5(self):
        if self.bo_portal:
            return ("SKIP", "--skip-portal")
        cfg = doc_env(ROOT / "portal" / "backend" / ".env")
        demo = doc_env(ROOT / "portal" / "backend" / ".env.example")
        if not cfg.get("ODOO_PASSWORD"):
            return ("SKIP", "thiếu portal/backend/.env: chạy scripts/setup_portal.py")
        if not shutil.which("node") or not shutil.which("npm"):
            return ("SKIP", "máy không có node/npm để chạy API portal")
        if not (ROOT / "portal" / "backend" / "node_modules").exists():
            return ("SKIP", "chưa npm install trong portal/backend")
        env_api = {"PORT": str(check_portal.CONG), "ODOO_URL": self.url, "ODOO_DB": self.db, "WEB_DIST": "",
                   "NODE_ENV": "test", "ODOO_USER": cfg["ODOO_USER"], "ODOO_PASSWORD": cfg["ODOO_PASSWORD"]}
        try:
            api, log = check_portal.chay_api(env_api)
        except Exception as e:  # noqa: BLE001 - build hay chạy API lỗi thì bỏ qua bước portal, không dừng cả demo
            return ("SKIP", f"không chạy được API portal: {e}")
        try:
            return self._portal(cfg, demo)
        finally:
            api.terminate()
            api.wait(10)
            log.close()

    def _portal(self, cfg, demo):
        od, nv = self.od, self.u[NV_KINH_DOANH]
        kh, sp, thung = self.kh("portal"), self.sp("portal"), self.kb["thung"]["portal"]
        khach = check_portal.Khach(f"http://127.0.0.1:{check_portal.CONG}")
        # Mật khẩu thật của khách demo không nằm trong Git: đặt mật khẩu ngẫu nhiên trên bản sao.
        login, mk = demo["PORTAL_DEMO_KHACH_SAN_LOGIN"], secrets.token_urlsafe(16)
        od("res.users", "write", od("res.users", "search", [("login", "=", login)]), {"password": mk})
        ma, me, _ = khach.goi("POST", "/auth/login", {"login": login, "password": mk})
        self.ok("5a", ma == 200 and me["customer"]["ref"] == kh["ref"], f"{kh['ten']} đăng nhập portal", f"{ma} {me}")
        truoc = dt.datetime.now(dt.timezone.utc)
        ma, don, _ = khach.goi("POST", "/orders", {"lines": [{"productId": sp["id"], "quantity": thung * sp["n"]}]})
        self.ok("5a", ma == 201 and don["status"]["label"] == "Chờ duyệt",
                f"đặt {thung} thùng {sp['ma']}: portal báo Chờ duyệt", f"{ma} {don}")
        so = self.doc("sale.order", don["id"], ["name", "state", "origin", "user_id", "commitment_date"])[0]
        act = od.search_read("mail.activity", [("res_model", "=", "sale.order"), ("res_id", "=", don["id"])],
                             ["summary", "user_id"])
        self.ok("5a", so["state"] == "draft" and so["origin"] == "Portal" and so["user_id"][1] == "NV kinh doanh"
                and any(a["summary"] == "Duyệt đơn từ portal" and a["user_id"][1] == "NV kinh doanh" for a in act),
                f"Odoo: báo giá {so['name']} nháp, Source Portal, Salesperson NV kinh doanh, việc "
                f"\"Duyệt đơn từ portal\"", f"{so} {act}")
        self.ngay_portal = check_portal.ngay_giao_mong_doi(truoc, cfg.get("ORDER_CUTOFF") or "17:00",
                                                           cfg.get("ORDER_TIMEZONE") or "Asia/Ho_Chi_Minh",
                                                           int(cfg.get("DELIVERY_HOUR") or 8))[0]
        goi(nv, "sale.order", "action_confirm", [don["id"]])
        so = self.doc("sale.order", don["id"], ["name", "state"])[0]
        p = self.phieu_cua(don["id"])
        self.ok("5b", so["state"] == "sale" and p and p["state"] == "assigned",
                f"NVKD Confirm: {so['name']} Sales Order, phiếu {p['name'] if p else ''} Ready", f"{so} {p}")
        self.kiem_han_khach("5b", p["id"], 60, "khách sạn")
        ma, ct, _ = khach.goi("GET", f"/orders/{don['id']}")
        self.ok("5b", ma == 200 and ct["status"]["label"] == "Đang soạn hàng",
                "portal của khách báo Đang soạn hàng", f"{ma} {ct.get('status') if isinstance(ct, dict) else ct}")
        self.don["portal"], self.phieu["portal"] = don["id"], p["id"]
        return f"{so['name']} từ portal → NVKD xác nhận, {p['name']} Ready, giao {self.ngay_portal}"

    def buoc_6(self):
        od, nv = self.od, self.u[NV_KINH_DOANH]
        kh, sp, thung = self.kh("minimart"), self.sp("minimart"), self.kb["thung"]["minimart"]
        so_id = nv("sale.order", "create", {"partner_id": kh["id"], "order_line": [
            (0, 0, {"product_id": sp["id"], "product_uom_qty": thung * sp["n"]})]})
        goi(nv, "sale.order", "action_confirm", [so_id])
        so = self.doc("sale.order", so_id, ["name", "state", "pl_credit_state", "amount_total"])[0]
        p = self.phieu_cua(so_id)
        self.ok("6a", so["state"] == "sale" and so["pl_credit_state"] == "none" and p and p["state"] == "assigned",
                f"{kh['ten']}: {so['name']} Sales Order ngay, không bị giữ, phiếu {p['name'] if p else ''} Ready",
                f"{so} {p}")
        self.kiem_han_khach("6a", p["id"], 50, "minimart")
        self.don["minimart"], self.phieu["minimart"] = so_id, p["id"]
        return f"{so['name']} {thung} thùng {sp['ma']}, {so['amount_total']:,.0f} đ, {p['name']} Ready"

    def buoc_7(self):
        od, nv, ql = self.od, self.u[NV_KINH_DOANH], self.u[QL_BAN_HANG]
        so_id = self.so_theo_ten(self.kb["bao_gia"]["vuot"])
        canh_bao = self.doc("sale.order", so_id, ["partner_credit_warning"], od=nv)[0]["partner_credit_warning"]
        goi(nv, "sale.order", "action_confirm", [so_id])
        so = self.doc("sale.order", so_id, ["name", "state", "pl_credit_state", "pl_credit_reason", "picking_ids"])[0]
        act = od.search_read("mail.activity", [("res_model", "=", "sale.order"), ("res_id", "=", so_id),
                                               ("pl_credit_hold", "=", True)], ["user_id"])
        ly_do = so["pl_credit_reason"] or ""
        print(f"    cảnh báo: {(canh_bao or '').splitlines()[0] if canh_bao else ''}")
        print(f"    lý do giữ: {ly_do}")
        self.ok("7a", canh_bao and so["state"] in ("draft", "sent") and so["pl_credit_state"] == "pending"
                and not so["picking_ids"], f"NVKD Confirm {so['name']}: vẫn Quotation, Pending Credit Approval, "
                                         f"chưa có phiếu xuất", f"{so}")
        self.ok("7a", "Exceeds credit limit" in ly_do and self.kb["no_cu"][0] in ly_do,
                f"lý do: vượt hạn mức và hóa đơn quá hạn {self.kb['no_cu'][0]}", ly_do)
        self.ok("7a", any(a["user_id"][1] == "Quản lý bán hàng" for a in act), "việc To-Do cho Quản lý bán hàng",
                f"{act}")
        goi(ql, "sale.order", "action_pl_credit_approve", [so_id])
        so = self.doc("sale.order", so_id, ["name", "state", "pl_credit_state"])[0]
        p = self.phieu_cua(so_id)
        self.ok("7b", so["state"] == "sale" and so["pl_credit_state"] == "approved" and p and p["state"] == "assigned",
                f"Quản lý bán hàng bấm Approve Credit: {so['name']} Sales Order, phiếu {p['name'] if p else ''} Ready",
                f"{so} {p}")
        self.don["vuot"], self.phieu["vuot"] = so_id, p["id"]
        return f"{so['name']}: pending → QL duyệt → sale, {p['name']}"

    # ------------------------------------------------------------------ C. kho - vận

    def buoc_8(self):
        nv = self.u[NV_KINH_DOANH]
        sp, lo = self.sp("fefo"), self.kb["lo_fefo"]
        kq, thieu = {}, {}
        for vai in ("tap_hoa", "khach_san"):
            so_id = self.so_theo_ten(self.kb["bao_gia"][vai])
            # Bấm như trên giao diện: đơn thiếu hàng thì hiện hộp hỏi, bấm Confirm Anyway.
            hoi = goi(nv, "sale.order", "action_pl_confirm", [so_id])
            hoi = hoi if isinstance(hoi, dict) and hoi.get("res_model") == "pl.sale.shortage.confirm" else None
            if hoi:
                bang = nv(hoi["res_model"], "read", [hoi["res_id"]], fields=["shortage_html"])[0]["shortage_html"]
                thieu[vai] = [o.strip() for o in re.findall(r"<td[^>]*>([^<]*)</td>", bang)]
                goi(nv, hoi["res_model"], "action_confirm_anyway", [hoi["res_id"]])
            so = self.doc("sale.order", so_id, ["name", "state", "pl_credit_state"])[0]
            p = self.phieu_cua(so_id)
            self.ok("8", so["state"] == "sale" and p, f"NVKD Confirm {so['name']} ({self.kh(vai)['ten']})", f"{so}")
            self.don[vai], self.phieu[vai] = so_id, p["id"]
            kq[vai] = [d for d in self.dong_giu(p["id"]) if d["sp"] == sp["id"]]
            for d in kq[vai]:
                print(f"    {vai}: lô {d['lo']} ở {d['o']}, {d['sl'] / sp['n']:g} thùng, còn "
                      f"{con_pct(d['han'], dt_odoo(d['date']), self.han_san_pham(sp['id'])):.1f}% lúc giao")
        th = {d["lo"] for d in kq["tap_hoa"]}
        ks = {d["lo"] for d in kq["khach_san"]}
        self.ok("8a", th == {lo[0]}, f"tạp hóa (30%) được lô gần nhất {lo[0]}", f"{th}")
        self.ok("8b", ks == {lo[1]}, f"khách sạn (60%) bỏ qua lô cận date {lo[0]}, lấy lô {lo[1]} (không lấy {lo[2]})",
                f"{ks}")
        n = self.sp("thieu")["n"]
        dat, co = self.kb["thung"]["thieu"] * n, self.kb["thieu_co_thung"] * n
        so = [int(re.sub(r"\D", "", o)) for o in thieu.get("tap_hoa", [])[1:]]
        self.ok("8c", list(thieu) == ["tap_hoa"] and so == [dat, co, dat - co],
                f"chỉ đơn tạp hóa bị hỏi thiếu hàng: Tea+ đặt {dat:g}, giao được {co:g}, thiếu {dat - co:g}",
                f"{thieu}")
        return f"tạp hóa {lo[0]}; khách sạn {lo[1]} (bỏ {lo[0]}); hỏi lại vì thiếu Tea+"

    def buoc_9(self):
        od, dp = self.od, self.u[DIEU_PHOI]
        ngay = max(d for d in (dt.date.fromisoformat(self.kb["ngay_giao"]), self.ngay_portal,
                               self.hom_nay + dt.timedelta(days=1)) if d)
        kho = od.search_read("stock.warehouse", [], ["id"])[0]["id"]
        plan = dp("pl.delivery.plan", "create", {"date": ngay.isoformat(), "warehouse_id": kho})
        goi(dp, "pl.delivery.plan", "action_compute_routes", [plan])
        trips = od.search_read("pl.delivery.trip", [("plan_id", "=", plan)],
                               ["vehicle_id", "capacity_kg", "weight", "stop_count", "total_km", "maps_url",
                                "maps_segment_count"])
        xe = od("pl.vehicle", "search_count", [])
        chua = od.search_read("pl.delivery.unassigned", [("plan_id", "=", plan)], ["picking_id", "reason"])
        for t in trips:
            print(f"    {t['vehicle_id'][1]}: {t['stop_count']} điểm, {t['weight']:,.0f}/{t['capacity_kg']:,.0f} kg, "
                  f"{t['total_km']:.1f} km, {t['maps_segment_count']} link Maps")
        print(f"    chưa xếp: {[(c['picking_id'][1], c['reason']) for c in chua]}")
        self.ok("9a", len(trips) == xe == 4 and len({t["vehicle_id"][0] for t in trips}) == 4
                and all(t["weight"] <= t["capacity_kg"] for t in trips),
                "Compute Routes: 4 chuyến cho 4 xe, không xe nào quá tải", f"{len(trips)} chuyến, {xe} xe")
        stops = od.search_read("pl.delivery.stop", [("plan_id", "=", plan)], ["trip_id", "picking_ids"])
        trong = {pk: s["trip_id"] for s in stops for pk in s["picking_ids"]}
        thieu = [v for v, pk in self.phieu.items() if pk not in trong]
        self.ok("9b", not thieu, f"{len(self.phieu)} phiếu của kịch bản đều nằm trong chuyến", f"thiếu {thieu}")
        self.ok("9c", all(t["maps_url"] and t["maps_url"].startswith("https://www.google.com/maps/dir/?api=1&")
                          and KHO_LAT_LNG in t["maps_url"] for t in trips),
                "mỗi chuyến có link Google Maps xuất phát từ kho")
        goi(dp, "pl.delivery.plan", "action_confirm", [plan])
        pl = self.doc("pl.delivery.plan", plan, ["name", "state", "trip_count"])[0]
        tr = self.doc("pl.delivery.trip", [t["id"] for t in trips], ["batch_id"])
        pk = self.doc("stock.picking", list(self.phieu.values()), ["name", "pl_trip_id", "pl_stop_sequence",
                                                                    "batch_id"])
        self.ok("9d", pl["state"] == "confirmed" and all(t["batch_id"] for t in tr)
                and all(p["pl_trip_id"] and p["pl_stop_sequence"] and p["batch_id"] for p in pk),
                f"Confirm: {pl['name']} Confirmed, mỗi chuyến 1 Batch Transfer, phiếu có xe và số thứ tự điểm",
                f"{pl} {pk}")
        self.plan, self.trip_cua = plan, {v: trong[p] for v, p in self.phieu.items()}
        for p in pk:
            print(f"    {p['name']}: {p['pl_trip_id'][1]}, điểm {p['pl_stop_sequence']}, {p['batch_id'][1]}")
        return f"{pl['name']} ngày giao {ngay:%d/%m/%Y}: {pl['trip_count']} chuyến, {sum(t['stop_count'] for t in trips)} điểm"

    def buoc_10(self):
        od, may = self.od, self.may
        trip = self.trip_cua["khach_san"]
        web = PhienWeb(self.url, self.db)
        web.dang_nhap_nguoi(THU_KHO, self.mk[THU_KHO])
        loai, pdf = web.tai(f"/report/pdf/pl_delivery_route.report_loading_sheet/{trip[0]}")
        self.ok("10a", "pdf" in loai and pdf[:4] == b"%PDF", f"Thủ kho in Loading Sheet của {trip[1]} (PDF)", loai)

        ton = od.search_read("stock.warehouse", [], ["lot_stock_id"])[0]["lot_stock_id"][0]
        o_ke = set(od("stock.location", "search", [("id", "child_of", ton), ("id", "!=", ton),
                                                   ("child_ids", "=", False)]))
        sai = []
        for vai, pk in self.phieu.items():
            for d in self.dong_giu(pk):
                if d["o_id"] not in o_ke:
                    sai.append((vai, d["o"]))
        self.ok("10b", not sai, "mọi dòng soạn hàng của các phiếu kịch bản lấy từ một ô kệ cụ thể (cột From)", f"{sai}")

        sp, lo = self.sp("fefo"), self.kb["lo_fefo"]
        pk = self.phieu["khach_san"]
        ten = self.doc("stock.picking", pk, ["name"])[0]["name"]
        ds = may.api("danh_sach", loai="xuat")
        self.ok("10c", any(p["ten"] == ten for p in ds), f"/scan Soạn hàng xuất có {ten}")
        kq = may.api("mo_phieu", picking_id=pk)
        man = kq["man_hinh"]
        o = self.kb["o_fefo"].split("/")[-1]
        self.ok("10c", kq["buoc"]["can"] == o, f"/scan nhắc quét ô nguồn {o}", f"{kq['buoc']}")
        o_ma = od.search_read("stock.location", [("complete_name", "=", self.kb["o_fefo"])], ["barcode"])[0]["barcode"]
        for ma in (o_ma, sp["barcode"]):
            kq = may.api("quet", man_hinh=man, ma=ma)
            man = kq.get("man_hinh", man)
        self.ok("10c", kq["buoc"]["can"] == lo[1], f"/scan nhắc lô {lo[1]}", f"{kq['buoc']}")
        kq = may.api("quet", man_hinh=man, ma=lo[0])
        man = kq.get("man_hinh", man)
        self.ok("10c", "Sai lô" in (kq.get("thong_bao", {}).get("noi_dung") or ""),
                f"quét nhầm lô cận date {lo[0]} báo Sai lô", f"{kq.get('thong_bao')}")
        kq = may.api("quet", man_hinh=man, ma=lo[1])
        tt = self.doc("stock.picking", pk, ["state"])[0]["state"]
        self.ok("10c", kq.get("xong") == ten and kq.get("da_soan") and tt == "assigned",
                f"quét đúng lô {lo[1]}: {ten} đã soạn, vẫn Ready, tồn chưa trừ", f"{kq} {tt}")
        return f"Loading Sheet {trip[1]}; {ten}: ô {o} → {sp['ma']} → {lo[1]} (nhầm {lo[0]} bị chặn) → đã soạn"

    def buoc_11(self):
        od, tk = self.od, self.u[DIEU_PHOI]
        try:
            goi(self.u[THU_KHO], "stock.picking", "button_validate", [self.phieu["khach_san"]])
            chan = "không bị chặn"
        except xmlrpc.client.Fault as e:
            chan = e.faultString
        self.ok("11a", "Only a delivery dispatcher" in chan, "Thủ kho không Validate được phiếu giao khách", chan[-200:])
        hoi = self.validate(tk, self.phieu["khach_san"], False)
        p = self.doc("stock.picking", self.phieu["khach_san"], ["name", "state"])[0]
        self.ok("11a", not hoi and p["state"] == "done", f"Điều phối Validate {p['name']} (khách sạn, đã soạn): Done", f"{p}")
        hoi = self.validate(tk, self.phieu["minimart"], False)
        p = self.doc("stock.picking", self.phieu["minimart"], ["name", "state"])[0]
        bo = od.search_read("stock.picking", [("backorder_id", "=", p["id"])], ["id"])
        self.ok("11a", not hoi and p["state"] == "done" and not bo, f"Validate {p['name']} (minimart): Done, đủ hàng",
                f"{p} hỏi backorder={hoi}")

        sp_f, sp_t = self.sp("fefo"), self.sp("thieu")
        hoi = self.validate(tk, self.phieu["tap_hoa"], True)
        p = self.doc("stock.picking", self.phieu["tap_hoa"], ["name", "state"])[0]
        bo = od.search_read("stock.picking", [("backorder_id", "=", p["id"])], ["name", "state", "move_ids"])
        giao = {m["product_id"][0]: m["quantity"] for m in od.search_read(
            "stock.move", [("picking_id", "=", p["id"])], ["product_id", "quantity"])}
        con = {m["product_id"][0]: m["product_uom_qty"] for m in od.search_read(
            "stock.move", [("picking_id", "in", [b["id"] for b in bo])], ["product_id", "product_uom_qty"])}
        co = self.kb["thieu_co_thung"]
        dat = self.kb["thung"]["thieu"]
        self.ok("11b", hoi and p["state"] == "done", f"Validate {p['name']} (tạp hóa): Odoo hỏi backorder, "
                                                    f"chọn Create Backorder → Done", f"{p} hỏi={hoi}")
        self.ok("11b", giao.get(sp_f["id"]) == sp_f["n"] and giao.get(sp_t["id"]) == co * sp_t["n"],
                f"giao 1 thùng {sp_f['ma']} + {co:g}/{dat} thùng {sp_t['ma']}", f"{giao}")
        self.ok("11b", len(bo) == 1 and bo[0]["state"] not in ("done", "cancel")
                and con == {sp_t["id"]: (dat - co) * sp_t["n"]},
                f"backorder {bo[0]['name'] if bo else ''} còn {dat - co:g} thùng {sp_t['ma']}", f"{bo} {con}")
        self.bo = bo[0]["name"]
        return f"minimart đủ; tạp hóa giao {co:g}/{dat} thùng Tea+, backorder {self.bo} {dat - co:g} thùng"

    # ------------------------------------------------------------------ D. thu tiền

    def buoc_12(self):
        od, kt = self.od, self.u[KE_TOAN]
        o2c = check_o2c.O2C(kt, self.url, self.db, self.hom_nay, False)
        self.hd = {}
        for vai, ma in (("tap_hoa", "12a"), ("minimart", "12b")):
            inv = o2c.xuat_hoa_don(self.don[vai])
            hd = self.doc("account.move", inv, ["name", "state", "amount_total"])[0]
            dong = od.search_read("account.move.line", [("move_id", "=", inv), ("display_type", "=", "product")],
                                  ["product_id", "quantity", "sale_line_ids"])
            sol = {l["id"]: l for l in od.search_read("sale.order.line", [("order_id", "=", self.don[vai])],
                                                       ["product_id", "product_uom_qty", "qty_delivered"])}
            mo_ta = ", ".join(f"{l['product_id'][1].split(']')[0][1:]} {l['quantity']:g}" for l in dong)
            self.ok(ma, hd["state"] == "posted" and dong and all(
                l["quantity"] == sum(sol[s]["qty_delivered"] for s in l["sale_line_ids"]) for l in dong),
                f"{self.kh(vai)['ten']}: {hd['name']} lập theo số đã giao ({mo_ta})", f"{dong} {sol}")
            if vai == "tap_hoa":
                tea = [l for l in dong if l["product_id"][0] == self.sp("thieu")["id"]]
                self.ok(ma, tea and tea[0]["quantity"] == self.kb["thieu_co_thung"] * self.sp("thieu")["n"],
                        f"dòng Tea+ {self.kb['thieu_co_thung']:g} thùng, không phải {self.kb['thung']['thieu']}",
                        f"{tea}")
            self.hd[vai] = hd
        return "; ".join(f"{v} {h['name']} {h['amount_total']:,.0f} đ" for v, h in self.hd.items())

    def buoc_13(self):
        od, kt = self.od, self.u[KE_TOAN]
        th, mm = self.hd["tap_hoa"], self.hd["minimart"]
        cash = od.search_read("account.journal", [("type", "=", "cash")], ["name"], order="id")[0]
        ctx = {"active_model": "account.move", "active_ids": [th["id"]]}
        wiz = kt("account.payment.register", "create", {"journal_id": cash["id"]}, context=ctx)
        goi(kt, "account.payment.register", "action_create_payments", [wiz], context=ctx)
        r = self.doc("account.move", th["id"], ["payment_state", "amount_residual"])[0]
        self.ok("13a", r["payment_state"] == "paid" and r["amount_residual"] == 0,
                f"{th['name']} (tạp hóa) Register Payment sổ {cash['name']}: Paid", f"{r}")
        tt = od.search_read("account.payment", [("journal_id", "=", cash["id"]), ("date", "=", self.hom_nay.isoformat()),
                                                ("payment_type", "=", "inbound")], ["name", "amount", "partner_id"])
        self.ok("13c", sum(t["amount"] for t in tt) == th["amount_total"],
                f"đối chiếu cuối ngày: sổ {cash['name']} thu {sum(t['amount'] for t in tt):,.0f} đ = hóa đơn {th['name']}",
                f"{tt}")
        r = self.doc("account.move", mm["id"], ["payment_state", "amount_residual", "amount_total", "invoice_date",
                                                "invoice_date_due", "invoice_payment_term_id"])[0]
        han = od.search_read("account.payment.term.line", [("payment_id", "=", r["invoice_payment_term_id"][0])],
                             ["nb_days"])[0]["nb_days"] if r["invoice_payment_term_id"] else None
        den_han = dt.date.fromisoformat(r["invoice_date"]) + dt.timedelta(days=han or 0)
        self.ok("13b", r["payment_state"] == "not_paid" and r["amount_residual"] == r["amount_total"]
                and r["invoice_date_due"] == den_han.isoformat() and han == 15,
                f"{mm['name']} (minimart) còn nợ {r['amount_residual']:,.0f} đ, đến hạn {den_han:%d/%m/%Y} "
                f"({r['invoice_payment_term_id'][1] if r['invoice_payment_term_id'] else ''})", f"{r}")
        return (f"tạp hóa {th['name']} thu tiền mặt {th['amount_total']:,.0f} đ; minimart {mm['name']} nợ "
                f"{r['amount_residual']:,.0f} đ đến {den_han:%d/%m/%Y}")

    def chay(self, bang):
        for so in range(14):
            bang.chay(so, getattr(self, f"buoc_{so}"))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--src", default=DB_CLEAN)
    p.add_argument("--db", default=DB_VERIFY)
    p.add_argument("--skip-portal", action="store_true", help="bỏ qua bước 5 (portal)")
    p.add_argument("--keep", action="store_true", help=f"không xóa {DB_VERIFY}")
    args = p.parse_args()
    if args.db == args.src or args.db in DB_CAM or args.db in ("pl_demo", DB_CLEAN):
        sys.exit(f"--db phải khác --src, pl_demo, {DB_CLEAN} và {sorted(DB_CAM)}")

    url = args.url.rstrip("/")
    ql = QuanLyDb(url)
    if not ql.co(args.src):
        sys.exit(f"Không có {args.src}: chạy python scripts/make_demo_db.py trước")
    if not os.environ.get("ODOO_PASSWORD"):
        os.environ["ODOO_PASSWORD"] = getpass.getpass("Mật khẩu Odoo của admin: ")
    ql.xoa(args.db)
    ql.nhan_ban(args.src, args.db)
    print(f"Đã nhân bản {args.src} thành {args.db}")
    bang = Bang()
    demo = None
    try:
        demo = Demo(ket_noi(url, args.db), url, args.db, args.skip_portal)
        demo.chay(bang)
    finally:
        bang.in_ra()
        if demo and demo.da_kiem:
            print("\n=== Điều kiểm đã PASS (mã dùng trong docs/demo_script.md)")
            for ma, nd in demo.da_kiem:
                if ma != "0":
                    print(f"{ma:<4} {nd}")
        if args.keep:
            print(f"\nGiữ database {args.db}")
        else:
            ql.xoa(args.db)
            print(f"\nĐã xóa {args.db}")
    bo = [str(s) for s, (kq, _) in bang.dong.items() if kq == "SKIP"]
    print("PASS: cả 13 bước demo đúng kết quả" + (f" (SKIP bước {', '.join(bo)})" if bo else ""))


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        sys.exit(f"FAIL: {e}")
    except xmlrpc.client.Fault as e:
        sys.exit(f"Lỗi từ Odoo: {check_o2c.loi_odoo(e)}")
    except OdooLoi as e:
        sys.exit(f"Lỗi từ Odoo: {e}")
    except (ConnectionError, OSError) as e:
        sys.exit(f"Không kết nối được Odoo: {e}. Kiểm tra docker compose ps và --url")
