#!/usr/bin/env python3
"""Kiểm tra portal khách hàng (portal/backend) với Odoo thật, trên bản nhân bản của database chính.

Nhân bản pl_moc (hoặc --src) thành pl_portal_check, chạy API (portal/backend/dist) trỏ vào bản nhân bản ở cổng riêng, rồi:

1. Đăng nhập: chưa đăng nhập gọi API → 401; sai mật khẩu → 401; đúng → 200, cookie httpOnly, /auth/me đúng khách.
2. Đặt hàng (khách sạn): POST /api/orders → Odoo có sale.order state draft, origin "Portal", đúng NVKD (Salesperson
   của khách, không có thì DEFAULT_SALESPERSON_LOGIN), giá khác 0 và bằng bảng giá của khách, commitment_date đúng
   giờ chốt, có activity "Duyệt đơn từ portal". Body có field lạ / sai kiểu / số lượng âm / giỏ rỗng / sản phẩm
   không bán → 400 và không sinh đơn.
3. Giao hàng: xác nhận đơn trong Odoo (FEFO giữ lô) → API "Đang soạn hàng"; lập tuyến và xác nhận kế hoạch → vẫn
   "Đang soạn hàng"; soạn xong → API "Đang giao" kèm xe, điểm X/Y, ngày giao; báo giao không thành công → API "Chờ
   giao lại" kèm ngày mới, lập kế hoạch ngày mới thì lại "Đang giao"; validate phiếu → API "Đã giao", lô/HSD từng
   dòng đúng như stock.move.line đã done.
4. Công nợ: xuất và post hóa đơn (lùi ngày cho quá hạn) → tổng nợ từ /api/debt-summary = tổng amount_residual_signed
   của hóa đơn đã post của khách trong Odoo; có hóa đơn quá hạn; PDF hóa đơn tải được.
5. Chéo khách: khách tạp hóa gọi đơn / PDF hóa đơn của khách sạn → 404; danh sách của tạp hóa không có đơn đó.
6. Giờ đặt: nhân viên xác nhận đơn thì Odoo ghi đè date_order, API vẫn trả giờ khách gửi đơn; đơn không phải từ
   portal giữ date_order (đơn lùi ngày). Danh sách sắp theo giờ đặt, các trang nối nhau đủ đơn, không trùng.
7. Trả hàng: giao đủ rồi trả một phần, trả hết → "Đã giao, có trả hàng" (phiếu trả chưa Done thì chưa tính); giao
   thiếu → "Giao thiếu", trả thêm vẫn "Giao thiếu"; số đã giao, số trả lại từng dòng đúng.
8. Giới hạn đăng nhập: sai mật khẩu liên tục → 429.

Cần: Odoo đang chạy, đã chạy scripts/setup_portal.py (portal/backend/.env) và scripts/portal_spike.py (mã khách,
login demo trong portal/backend/.env.example), đã `npm install` trong portal/backend. Mật khẩu 2 khách demo do
script này đặt ngẫu nhiên trên bản nhân bản. Script tự build API.

    python scripts/check_portal.py
    python scripts/check_portal.py --keep     # giữ pl_portal_check để xem trên giao diện
    python scripts/check_portal.py --src pl_moc_new   # kiểm database vừa dựng, trước khi thay pl_moc

Mật khẩu admin Odoo lấy từ ODOO_PASSWORD (không có thì hỏi); master từ ODOO_MASTER_PASSWORD hoặc config/odoo.conf.
Sai điều nào thì in FAIL, mã thoát khác 0; database check vẫn bị xóa, trừ khi có --keep.
"""

import argparse
import datetime as dt
import getpass
import http.cookiejar
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from portal_spike import JsonRpc, OdooLoi, Phien, cap_portal, doc_env, mat_khau_master  # noqa: E402
from setup_portal import EMAIL_MAC_DINH, LOGIN as PORTAL_API, NHOM as NHOM_PORTAL_API  # noqa: E402

DB_GOC = "pl_moc"
DB_CHECK = "pl_portal_check"
API_DIR = ROOT / "portal" / "backend"
CONG = 3998
GIOI_HAN_LOGIN = 6


class Sai(AssertionError):
    pass


def kiem(dung, thong_diep):
    if not dung:
        raise Sai(thong_diep)


# ---------------------------------------------------------------- HTTP client có cookie

class Khach:
    """Một trình duyệt: giữ cookie riêng."""

    def __init__(self, base):
        self.base = base
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def goi(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(f"{self.base}/api{path}", data=data, method=method,
                                     headers={"Content-Type": "application/json"} if data else {})
        try:
            with self.op.open(req, timeout=120) as r:
                raw, ma, ctype, hdr = r.read(), r.status, r.headers.get("Content-Type", ""), r.headers
        except urllib.error.HTTPError as e:
            raw, ma, ctype, hdr = e.read(), e.code, e.headers.get("Content-Type", ""), e.headers
        val = json.loads(raw) if "json" in ctype and raw else raw
        return ma, val, hdr

    def cookie(self, ten):
        return next((c for c in self.jar if c.name == ten), None)


# ---------------------------------------------------------------- chạy API

def chay_api(env_api):
    print("Build portal/backend ...")
    subprocess.run(["npm", "run", "build", "--silent"], cwd=API_DIR, check=True)
    log = open(ROOT / "portal" / "backend" / "check_portal.log", "w", encoding="utf-8")
    env = {**os.environ, **env_api}
    p = subprocess.Popen(["node", "dist/main.js"], cwd=API_DIR, env=env, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(60):
        if p.poll() is not None:
            raise Sai(f"API thoát sớm (mã {p.returncode}), xem portal/backend/check_portal.log")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{CONG}/api/health", timeout=2) as r:
                if r.status == 200:
                    return p, log
        except OSError:
            time.sleep(0.5)
    p.terminate()
    raise Sai("API không lên sau 30 giây")


# ---------------------------------------------------------------- tiện ích Odoo

def ngay_giao_mong_doi(luc, cutoff, tz, gio_giao):
    """Như portal/backend/src/orders/delivery-date.ts."""
    vn = luc.astimezone(ZoneInfo(tz))
    ch, cm = map(int, cutoff.split(":"))
    them = 1 if (vn.hour, vn.minute) < (ch, cm) else 2
    ngay = vn.date() + dt.timedelta(days=them)
    giao = dt.datetime.combine(ngay, dt.time(gio_giao), ZoneInfo(tz)).astimezone(dt.timezone.utc)
    return ngay, giao.strftime("%Y-%m-%d %H:%M:%S")


def iso(odoo_dt):
    return f"{odoo_dt.replace(' ', 'T')}Z" if odoo_dt else None


# ---------------------------------------------------------------- các bước

class Check:
    def __init__(self, ad, base, demo, cfg):
        self.ad, self.base, self.demo, self.cfg = ad, base, demo, cfg
        self.ket_qua = []
        self.don_id = self.hd_id = None
        self.hang = None  # (sản phẩm, số lượng) còn đủ tồn cho vài đơn
        self.ks = None

    def buoc(self, ten, ham):
        try:
            chi_tiet = ham()
            self.ket_qua.append((ten, "PASS", chi_tiet or ""))
            print(f"PASS {ten}: {chi_tiet or ''}")
        except Sai as e:
            self.ket_qua.append((ten, "FAIL", str(e)))
            print(f"FAIL {ten}: {e}")
        except OdooLoi as e:
            self.ket_qua.append((ten, "FAIL", f"Odoo: {e}"))
            print(f"FAIL {ten}: Odoo: {e}")

    def partner(self, khoa):
        ref = self.demo[f"PORTAL_DEMO_{khoa}_REF"]
        p = self.ad.sr("res.partner", [("ref", "=", ref), ("parent_id", "=", False)], ["id", "user_id"])
        kiem(p, f"không có khách {ref}")
        return p[0]

    def chi_tiet(self, don_id):
        ma, d, _ = self.ks.goi("GET", f"/orders/{don_id}")
        kiem(ma == 200, f"GET /orders/{don_id}: HTTP {ma} {d}")
        return d

    def dat(self, sl):
        ma, d, _ = self.ks.goi("POST", "/orders", {"lines": [{"productId": self.hang[0], "quantity": sl}]})
        kiem(ma == 201, f"POST /orders: HTTP {ma} {d}")
        return d["id"]

    def phieu_giu_hang(self, don_id):
        """Xác nhận đơn, trả id phiếu xuất đã giữ hàng."""
        self.ad("sale.order", "action_confirm", [don_id])
        pk = self.ad.sr("stock.picking", [("sale_id", "=", don_id), ("picking_type_code", "=", "outgoing")], ["state"])
        kiem(len(pk) == 1, f"đơn {don_id} có {len(pk)} phiếu xuất")
        if pk[0]["state"] != "assigned":
            self.ad("stock.picking", "action_assign", [pk[0]["id"]])
        return pk[0]["id"]

    def hoan_tat(self, pick_id, sl=None):
        """Validate phiếu một dòng hàng; sl: số thực giao hoặc thực nhận, phần thiếu bỏ (No Backorder)."""
        ad = self.ad
        moves = ad("stock.move", "search", [("picking_id", "=", pick_id)])
        # quantity trước picked: picked chốt số đã lấy (qty_picked của OCA) theo quantity đang có.
        ad("stock.move", "write", moves, {**({} if sl is None else {"quantity": sl}), "picked": True})
        kq = ad("stock.picking", "button_validate", [pick_id])
        if isinstance(kq, dict) and kq.get("res_model") == "stock.backorder.confirmation":
            ctx = kq.get("context", {})
            w = ad("stock.backorder.confirmation", "create", {"pick_ids": [(4, pick_id)]}, context=ctx)
            ad("stock.backorder.confirmation", "process_cancel_backorder", [w], context=ctx)
        tt = ad("stock.picking", "read", [pick_id], ["state"])[0]["state"]
        kiem(tt == "done", f"phiếu {pick_id} {tt}, cần done")

    def tao_phieu_tra(self, pick_id, sl):
        """Return trên phiếu đã giao, như bấm nút; trả id phiếu trả (chưa Validate)."""
        ad, ctx = self.ad, {"active_id": pick_id, "active_ids": [pick_id], "active_model": "stock.picking"}
        w = ad("stock.return.picking", "create", {"picking_id": pick_id}, context=ctx)
        dong = ad("stock.return.picking", "read", [w], ["product_return_moves"])[0]["product_return_moves"]
        kiem(len(dong) == 1, f"wizard Return có {len(dong)} dòng")
        ad("stock.return.picking.line", "write", dong, {"quantity": sl})
        return ad("stock.return.picking", "action_create_returns", [w], context=ctx)["res_id"]

    def dang_nhap(self, khoa):
        k = Khach(self.base)
        ma, me, hdr = k.goi("POST", "/auth/login", {"login": self.demo[f"PORTAL_DEMO_{khoa}_LOGIN"],
                                                    "password": self.demo[f"PORTAL_DEMO_{khoa}_PASSWORD"]})
        kiem(ma == 200, f"đăng nhập {khoa}: HTTP {ma} {me}")
        return k, me, hdr

    # 1 ------------------------------------------------------------------
    def b1_dang_nhap(self):
        an_danh = Khach(self.base)
        for path in ("/orders", "/orders/1", "/invoices", "/debt-summary", "/products", "/auth/me"):
            ma, _, _ = an_danh.goi("GET", path)
            kiem(ma == 401, f"GET {path} chưa đăng nhập trả {ma}, cần 401")
        ma, _, _ = an_danh.goi("POST", "/orders", {"lines": [{"productId": 1, "quantity": 1}]})
        kiem(ma == 401, f"POST /orders chưa đăng nhập trả {ma}")
        ma, body, _ = an_danh.goi("POST", "/auth/login", {"login": self.demo["PORTAL_DEMO_KHACH_SAN_LOGIN"],
                                                          "password": "sai-mat-khau"})
        kiem(ma == 401, f"sai mật khẩu trả {ma}, cần 401")
        kiem(an_danh.cookie("pl_portal") is None, "sai mật khẩu mà vẫn có cookie")

        self.ks, me, hdr = self.dang_nhap("KHACH_SAN")
        sc = hdr.get_all("Set-Cookie") or []
        kiem(any("pl_portal=" in c and "HttpOnly" in c and "SameSite=Lax" in c for c in sc),
             f"cookie phiên thiếu HttpOnly/SameSite=Lax: {sc}")
        kiem(me["customer"]["ref"] == self.demo["PORTAL_DEMO_KHACH_SAN_REF"], f"/auth/login trả khách {me['customer']}")
        ma, me2, _ = self.ks.goi("GET", "/auth/me")
        kiem(ma == 200 and me2["customer"]["id"] == me["customer"]["id"], f"/auth/me: {ma} {me2}")
        return f"401 khi chưa đăng nhập (7 route), sai mật khẩu 401; {me['customer']['ref']} đăng nhập OK, cookie HttpOnly"

    # 2 ------------------------------------------------------------------
    def b2_dat_hang(self):
        kiem(self.ks, "khách sạn chưa đăng nhập được ở bước 1")
        ad, kh = self.ad, self.partner("KHACH_SAN")
        pl = ad("res.partner", "read", [kh["id"]], ["property_product_pricelist"])[0]["property_product_pricelist"]
        kiem(pl, "khách sạn không có bảng giá")
        items = ad.sr("product.pricelist.item", [("pricelist_id", "=", pl[0]), ("applied_on", "=", "1_product"),
                                                 ("compute_price", "=", "fixed")],
                      ["product_tmpl_id", "fixed_price", "min_quantity"], order="id")
        chon = None
        for it in items:
            sp = ad.sr("product.product", [("product_tmpl_id", "=", it["product_tmpl_id"][0]), ("sale_ok", "=", True)],
                       ["qty_available"], limit=1)
            sl = max(1.0, it["min_quantity"])
            if sp and sp[0]["qty_available"] >= sl * 2:
                chon = (sp[0]["id"], sl, it["fixed_price"])
                break
        kiem(chon, "không tìm được sản phẩm có giá sỉ khách sạn và đủ tồn")
        sp_id, sl, gia = chon
        self.hang = (sp_id, sl)
        so_cu = ad("sale.order", "search_count", [("origin", "=", "Portal")])

        # body sai: phải 400, không tạo đơn
        sai = {
            "field lạ partnerId": {"partnerId": 1, "lines": [{"productId": sp_id, "quantity": sl}]},
            "productId sai kiểu": {"lines": [{"productId": "abc", "quantity": 1}]},
            "quantity chuỗi": {"lines": [{"productId": sp_id, "quantity": "5"}]},
            "quantity âm": {"lines": [{"productId": sp_id, "quantity": -1}]},
            "giỏ rỗng": {"lines": []},
            "field lạ trong dòng": {"lines": [{"productId": sp_id, "quantity": 1, "price": 1}]},
            "sản phẩm không có": {"lines": [{"productId": 99999999, "quantity": 1}]},
        }
        for ten, body in sai.items():
            ma, res, _ = self.ks.goi("POST", "/orders", body)
            kiem(ma == 400, f"{ten}: HTTP {ma} {res}, cần 400")
        kiem(ad("sale.order", "search_count", [("origin", "=", "Portal")]) == so_cu, "body sai mà vẫn sinh đơn")

        truoc = dt.datetime.now(dt.timezone.utc)
        ma, don, _ = self.ks.goi("POST", "/orders", {"lines": [{"productId": sp_id, "quantity": sl}],
                                                     "note": "Giao cổng sau"})
        sau = dt.datetime.now(dt.timezone.utc)
        kiem(ma == 201, f"POST /orders: HTTP {ma} {don}")
        kiem(don["status"]["label"] == "Chờ duyệt", f"trạng thái đơn mới {don['status']}")
        self.don_id = don["id"]

        so = ad("sale.order", "read", [self.don_id], ["state", "origin", "user_id", "commitment_date", "partner_id",
                                                      "order_line", "name"])[0]
        kiem(so["state"] == "draft", f"{so['name']} state {so['state']}, cần draft")
        kiem(so["origin"] == "Portal", f"origin {so['origin']}")
        kiem(so["partner_id"][0] == kh["id"], f"partner_id {so['partner_id']}")
        if kh["user_id"]:
            nvkd = kh["user_id"][0]
        else:
            login = self.cfg.get("DEFAULT_SALESPERSON_LOGIN") or "admin"
            nvkd = ad.sr("res.users", [("login", "=", login)], ["id"])[0]["id"]
        kiem(so["user_id"] and so["user_id"][0] == nvkd, f"user_id {so['user_id']}, cần user {nvkd}")
        dong = ad("sale.order.line", "read", so["order_line"], ["price_unit", "product_id", "product_uom_qty"])
        kiem(len(dong) == 1 and dong[0]["price_unit"] > 0, f"dòng đơn {dong}")
        kiem(abs(dong[0]["price_unit"] - gia) < 0.005, f"price_unit {dong[0]['price_unit']} ≠ giá sỉ {gia}")
        cfg = self.cfg
        mong = {ngay_giao_mong_doi(t, cfg.get("ORDER_CUTOFF") or "17:00", cfg.get("ORDER_TIMEZONE") or "Asia/Ho_Chi_Minh",
                                   int(cfg.get("DELIVERY_HOUR") or 8)) for t in (truoc, sau)}
        kiem(so["commitment_date"] in {m[1] for m in mong}, f"commitment_date {so['commitment_date']}, cần {mong}")
        self.ngay_giao = next(m[0] for m in mong if m[1] == so["commitment_date"])
        act = ad.sr("mail.activity", [("res_model", "=", "sale.order"), ("res_id", "=", self.don_id)],
                    ["summary", "user_id"])
        kiem(any(a["summary"] == "Duyệt đơn từ portal" and a["user_id"][0] == nvkd for a in act),
             f"thiếu activity cho NVKD: {act}")
        gio = truoc.astimezone(ZoneInfo(cfg.get("ORDER_TIMEZONE") or "Asia/Ho_Chi_Minh")).strftime("%H:%M")
        return (f"{so['name']} draft, origin Portal, NVKD {so['user_id'][1]}, giá {gia:,.0f} = bảng giá, "
                f"đặt lúc {gio} → giao {self.ngay_giao} ({so['commitment_date']} UTC), activity OK; 7 body sai → 400")

    # 3 ------------------------------------------------------------------
    def b3_giao_hang(self):
        kiem(self.don_id, "chưa có đơn từ bước 2")
        ad = self.ad
        ad("sale.order", "action_confirm", [self.don_id])
        pk = ad.sr("stock.picking", [("sale_id", "=", self.don_id), ("picking_type_code", "=", "outgoing")],
                   ["state", "name", "picking_type_id", "scheduled_date"])
        kiem(len(pk) == 1, f"đơn có {len(pk)} phiếu xuất")
        pk = pk[0]
        if pk["state"] != "assigned":
            ad("stock.picking", "action_assign", [pk["id"]])
        pk = ad("stock.picking", "read", [pk["id"]], ["state", "name", "picking_type_id", "scheduled_date"])[0]
        kiem(pk["state"] == "assigned", f"{pk['name']} {pk['state']}, cần Ready (thiếu tồn?)")
        ma, d, _ = self.ks.goi("GET", f"/orders/{self.don_id}")
        kiem(ma == 200 and d["status"]["label"] == "Đang soạn hàng", f"sau xác nhận: {ma} {d.get('status')}")

        kho = ad("stock.picking.type", "read", [pk["picking_type_id"][0]], ["warehouse_id"])[0]["warehouse_id"][0]
        plan = ad("pl.delivery.plan", "create", {"date": str(self.ngay_giao), "warehouse_id": kho})
        ad("pl.delivery.plan", "action_compute_routes", [plan])
        ad("pl.delivery.plan", "action_confirm", [plan])
        pk2 = ad("stock.picking", "read", [pk["id"]], ["pl_trip_id", "pl_stop_sequence"])[0]
        kiem(pk2["pl_trip_id"], f"{pk['name']} không được xếp chuyến (kế hoạch {self.ngay_giao})")
        trip = ad("pl.delivery.trip", "read", [pk2["pl_trip_id"][0]], ["vehicle_id", "stop_count", "date"])[0]
        ma, d, _ = self.ks.goi("GET", f"/orders/{self.don_id}")
        st = d["status"]
        mong = {"vehicle": trip["vehicle_id"][1], "stop": pk2["pl_stop_sequence"], "stops": trip["stop_count"],
                "date": trip["date"]}
        kiem(st["label"] == "Đang soạn hàng", f"đã lập tuyến, chưa soạn: {st}, cần Đang soạn hàng")

        # Soạn đủ như máy quét /scan ghi: qty_picked từng dòng, rồi kết thúc soạn.
        for m in ad.sr("stock.move.line", [("picking_id", "=", pk["id"])], ["quantity"]):
            ad("stock.move.line", "write", [m["id"]], {"qty_picked": m["quantity"]})
        ad("stock.picking", "action_pl_finish_picking", [pk["id"]])
        soan = ad("stock.picking", "read", [pk["id"]], ["pl_pick_state"])[0]["pl_pick_state"]
        kiem(soan == "picked", f"kết thúc soạn: {soan}, cần picked")
        ma, d, _ = self.ks.goi("GET", f"/orders/{self.don_id}")
        st = d["status"]
        kiem(st["label"] == "Đang giao" and st.get("delivery") == mong, f"soạn xong: {st}, cần {mong}")
        kiem("maps" not in json.dumps(d).lower(), "chi tiết đơn có link bản đồ")

        # Khách vắng: phiếu rời chuyến, dời một ngày, kế hoạch của ngày mới lấy lại.
        ngay_moi = str(self.ngay_giao + dt.timedelta(days=1))
        w = ad("pl.delivery.failed", "create", {"picking_ids": [(6, 0, [pk["id"]])], "reason": "absent", "new_date": ngay_moi})
        ad("pl.delivery.failed", "action_apply", [w])
        ma, d, _ = self.ks.goi("GET", f"/orders/{self.don_id}")
        st = d["status"]
        hen = ad("stock.picking", "read", [pk["id"]], ["scheduled_date"])[0]["scheduled_date"]
        kiem(st["label"] == "Chờ giao lại" and dt.datetime.fromisoformat(st["redeliveryDate"].replace("Z", "+00:00"))
             == dt.datetime.fromisoformat(hen + "+00:00"), f"giao không thành công: {st}, phiếu dời tới {hen}")
        plan = ad("pl.delivery.plan", "create", {"date": ngay_moi, "warehouse_id": kho})
        ad("pl.delivery.plan", "action_compute_routes", [plan])
        ad("pl.delivery.plan", "action_confirm", [plan])
        ma, d, _ = self.ks.goi("GET", f"/orders/{self.don_id}")
        kiem(d["status"]["label"] == "Đang giao" and d["status"]["delivery"]["date"] == ngay_moi, f"giao lại: {d['status']}")

        moves = ad("stock.move", "search", [("picking_id", "=", pk["id"])])
        ad("stock.move", "write", moves, {"picked": True})
        kq = ad("stock.picking", "button_validate", [pk["id"]])
        kiem(not isinstance(kq, dict), f"validate trả wizard {kq.get('res_model') if isinstance(kq, dict) else kq}")
        kiem(ad("stock.picking", "read", [pk["id"]], ["state"])[0]["state"] == "done", "phiếu chưa done")

        ma, d, _ = self.ks.goi("GET", f"/orders/{self.don_id}")
        kiem(d["status"]["label"] == "Đã giao", f"sau giao: {d['status']}")
        ml = ad.sr("stock.move.line", [("picking_id", "=", pk["id"]), ("state", "=", "done")],
                   ["lot_id", "expiration_date", "quantity"], order="id")
        mong_lo = sorted((m["lot_id"][1] if m["lot_id"] else "", iso(m["expiration_date"]), m["quantity"]) for m in ml)
        api_lo = sorted((x["lot"], x["expirationDate"], x["quantity"]) for ln in d["lines"] for x in ln["lots"])
        kiem(mong_lo and api_lo == mong_lo, f"lô/HSD API {api_lo} ≠ stock.move.line {mong_lo}")
        kiem(all(x[0] and x[1] for x in api_lo), f"có dòng thiếu lô hoặc HSD: {api_lo}")
        return (f"Đang soạn hàng (cả khi đã lập tuyến) → soạn xong → Đang giao (xe {mong['vehicle']}, điểm {mong['stop']}/{mong['stops']}, "
                f"{mong['date']}) → Đã giao; lô/HSD khớp {len(ml)} move line: "
                + ", ".join(f"{a} HSD {b[:10]}" for a, b, _ in api_lo))

    # 4 ------------------------------------------------------------------
    def b4_cong_no(self):
        kiem(self.don_id, "chưa có đơn từ bước 2")
        ad, kh = self.ad, self.partner("KHACH_SAN")
        ctx = {"active_model": "sale.order", "active_ids": [self.don_id], "active_id": self.don_id}
        cu = set(ad("sale.order", "read", [self.don_id], ["invoice_ids"])[0]["invoice_ids"])
        wiz = ad("sale.advance.payment.inv", "create", {"advance_payment_method": "delivered"}, context=ctx)
        ad("sale.advance.payment.inv", "create_invoices", [wiz], context=ctx)
        moi = sorted(set(ad("sale.order", "read", [self.don_id], ["invoice_ids"])[0]["invoice_ids"]) - cu)
        kiem(len(moi) == 1, f"tạo {len(moi)} hóa đơn")
        self.hd_id = moi[0]
        ad("account.move", "write", moi, {"invoice_date": str(dt.date.today() - dt.timedelta(days=45))})
        ad("account.move", "action_post", moi)

        posted = ad.sr("account.move", [("commercial_partner_id", "=", kh["id"]), ("state", "=", "posted"),
                                        ("move_type", "in", ["out_invoice", "out_refund"])],
                       ["amount_residual_signed"])
        tong_odoo = round(sum(m["amount_residual_signed"] for m in posted), 2)
        ma, s, _ = self.ks.goi("GET", "/debt-summary")
        kiem(ma == 200, f"/debt-summary {ma} {s}")
        kiem(abs(s["totalDue"] - tong_odoo) < 0.01, f"tổng nợ API {s['totalDue']} ≠ Odoo {tong_odoo}")
        kiem(s["overdueCount"] >= 1 and s["oldestOverdueDays"] > 0, f"không thấy quá hạn: {s}")
        ma, ds, _ = self.ks.goi("GET", "/invoices?status=unpaid")
        kiem(ma == 200 and any(i["id"] == self.hd_id and i["daysOverdue"] > 0 for i in ds["items"]),
             f"/invoices?status=unpaid thiếu hóa đơn quá hạn: {ds}")
        ma, pdf, hdr = self.ks.goi("GET", f"/invoices/{self.hd_id}/pdf")
        kiem(ma == 200 and hdr.get("Content-Type", "").startswith("application/pdf") and pdf[:5] == b"%PDF-",
             f"PDF: HTTP {ma} {hdr.get('Content-Type')}")
        return (f"tổng nợ API {s['totalDue']:,.0f} = Σ amount_residual_signed Odoo ({len(posted)} chứng từ); "
                f"{s['overdueCount']} quá hạn, lâu nhất {s['oldestOverdueDays']} ngày; PDF {len(pdf)} byte")

    # 5 ------------------------------------------------------------------
    def b5_cheo_khach(self):
        kiem(self.don_id and self.hd_id, "thiếu đơn/hóa đơn của khách sạn từ bước trước")
        th, me, _ = self.dang_nhap("TAP_HOA")
        for path in (f"/orders/{self.don_id}", f"/invoices/{self.hd_id}/pdf"):
            ma, body, _ = th.goi("GET", path)
            kiem(ma == 404, f"{me['customer']['ref']} GET {path} của khách sạn trả {ma}, cần 404")
        ma, ds, _ = th.goi("GET", "/orders?limit=50")
        kiem(ma == 200 and all(o["id"] != self.don_id for o in ds["items"]), "đơn khách sạn lọt vào danh sách tạp hóa")
        ma, hd, _ = th.goi("GET", "/invoices?limit=50")
        kiem(ma == 200 and all(i["id"] != self.hd_id for i in hd["items"]), "hóa đơn khách sạn lọt vào danh sách tạp hóa")
        ma, _, _ = th.goi("GET", "/orders/abc")
        kiem(ma == 400, f"/orders/abc trả {ma}, cần 400")
        return f"{me['customer']['ref']} gọi đơn {self.don_id} / PDF hóa đơn {self.hd_id} của khách sạn → 404"

    # 6 ------------------------------------------------------------------
    def b6_gio_dat(self):
        kiem(self.hang, "chưa chọn được sản phẩm ở bước 2")
        ad, (_, sl), kh = self.ad, self.hang, self.partner("KHACH_SAN")
        truoc = self.dat(sl)
        gio_dat = self.chi_tiet(truoc)["dateOrder"]
        # Odoo ghi giờ tới giây: chờ để đơn sau và lúc xác nhận khác giờ đơn trước.
        time.sleep(1.5)
        sau = self.dat(sl)
        time.sleep(1.5)
        ad("sale.order", "action_confirm", [truoc])
        so = ad("sale.order", "read", [truoc], ["name", "date_order", "create_date"])[0]
        kiem(so["date_order"] > so["create_date"], f"xác nhận mà Odoo không đổi date_order: {so}")
        d = self.chi_tiet(truoc)
        kiem(d["dateOrder"] == gio_dat == iso(so["create_date"]),
             f"giờ đặt trước xác nhận {gio_dat}, sau {d['dateOrder']}, create_date {so['create_date']}")

        lui = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=30)).strftime("%Y-%m-%d 01:00:00")
        cu = ad("sale.order", "create", {"partner_id": kh["id"], "date_order": lui})
        kiem(self.chi_tiet(cu)["dateOrder"] == iso(lui), f"đơn lùi ngày {lui}: API {self.chi_tiet(cu)['dateOrder']}")

        ma, ds, _ = self.ks.goi("GET", "/orders?limit=50")
        kiem(ma == 200 and ds["total"] == len(ds["items"]), f"/orders?limit=50: {ma}, tổng {ds.get('total')}")
        ids = [o["id"] for o in ds["items"]]
        gio = [o["dateOrder"] for o in ds["items"]]
        kiem(gio == sorted(gio, reverse=True), f"danh sách không theo giờ đặt: {gio}")
        kiem(ids.index(sau) < ids.index(truoc) < ids.index(cu), f"thứ tự {ids}, cần {sau}, {truoc}, ..., {cu}")
        trang = []
        for i in range(1, len(ids) // 2 + 2):
            trang += [o["id"] for o in self.ks.goi("GET", f"/orders?limit=2&page={i}")[1]["items"]]
        kiem(trang == ids, f"nối các trang ra {trang}, cần {ids}")
        return (f"{so['name']} đặt {so['create_date']}, xác nhận làm date_order thành {so['date_order']}, API vẫn giờ đặt; "
                f"đơn lùi ngày giữ {lui[:10]}; {len(ids)} đơn đúng thứ tự, phân trang khớp")

    # 7 ------------------------------------------------------------------
    def b7_tra_hang(self):
        kiem(self.hang, "chưa chọn được sản phẩm ở bước 2")
        sl = max(4.0, self.hang[1])

        def xem(don_id, nhan, giao, tra, luc):
            d = self.chi_tiet(don_id)
            ln = d["lines"][0]
            kiem(d["status"]["label"] == nhan and (ln["delivered"], ln["returned"]) == (giao, tra),
                 f"{luc}: {d['status']}, giao {ln['delivered']}, trả {ln['returned']}; cần {nhan}, {giao}, {tra}")
            kiem(sum(x["quantity"] for x in ln["lots"]) == giao, f"{luc}: lô đã giao {ln['lots']}, cần tổng {giao}")
            ds = self.ks.goi("GET", "/orders?limit=50")[1]["items"]
            kiem(next(o for o in ds if o["id"] == don_id)["status"] == d["status"], f"{luc}: danh sách khác chi tiết")
            return d["status"]

        du = self.dat(sl)
        pk = self.phieu_giu_hang(du)
        self.hoan_tat(pk)
        xem(du, "Đã giao", sl, 0, "giao đủ")
        tra = self.tao_phieu_tra(pk, 1)
        xem(du, "Đã giao", sl, 0, "phiếu trả chưa Done")
        self.hoan_tat(tra)
        xem(du, "Đã giao, có trả hàng", sl, 1, "giao đủ, trả 1")
        self.hoan_tat(self.tao_phieu_tra(pk, sl - 1))
        xem(du, "Đã giao, có trả hàng", sl, sl, "giao đủ, trả hết")

        thieu = self.dat(sl)
        pk = self.phieu_giu_hang(thieu)
        self.hoan_tat(pk, sl - 1)
        xem(thieu, "Giao thiếu", sl - 1, 0, "giao thiếu 1")
        self.hoan_tat(self.tao_phieu_tra(pk, 1))
        st = xem(thieu, "Giao thiếu", sl - 1, 1, "giao thiếu 1, trả 1")
        kiem("trả lại" in (st.get("note") or ""), f"giao thiếu và trả: thiếu ghi chú trả hàng: {st}")
        return (f"giao đủ {sl:g}, trả 1 rồi trả hết → Đã giao, có trả hàng; giao {sl - 1:g}/{sl:g} → Giao thiếu, "
                f"trả thêm 1 vẫn Giao thiếu")

    # 8 ------------------------------------------------------------------
    def b8_gioi_han(self):
        k = Khach(self.base)
        for lan in range(1, GIOI_HAN_LOGIN + 3):
            ma, _, _ = k.goi("POST", "/auth/login", {"login": "khong-co@portal-demo.test", "password": "x"})
            if ma == 429:
                return f"bị chặn 429 ở lần thử thứ {lan} (LOGIN_RATE_LIMIT={GIOI_HAN_LOGIN}, tính cả các lần trước)"
            kiem(ma == 401, f"lần {lan}: HTTP {ma}")
        raise Sai(f"thử sai {GIOI_HAN_LOGIN + 2} lần vẫn không bị 429")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://localhost:8069")
    ap.add_argument("--src", default=DB_GOC, help="database nhân bản ra bản kiểm tra (mặc định %(default)s)")
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    if args.src == DB_CHECK:
        sys.exit(f"--src phải khác {DB_CHECK}")

    cfg = doc_env(API_DIR / ".env")
    demo = doc_env(API_DIR / ".env.example")
    if not cfg.get("ODOO_PASSWORD") or not cfg.get("JWT_SECRET"):
        sys.exit("Thiếu portal/backend/.env: chạy python scripts/setup_portal.py trước")
    if not all(demo.get(f"PORTAL_DEMO_{k}_{t}") for k in ("KHACH_SAN", "TAP_HOA") for t in ("REF", "LOGIN")):
        sys.exit("Thiếu tài khoản demo trong portal/backend/.env.example: chạy python scripts/portal_spike.py trước")

    pw_admin = os.environ.get("ODOO_PASSWORD") or getpass.getpass("Mật khẩu Odoo của admin: ")
    master = mat_khau_master()
    goc = JsonRpc(args.url, None)
    if DB_CHECK in goc.call("db", "list"):
        goc.call("db", "drop", master, DB_CHECK)
    print(f"Nhân bản {args.src} → {DB_CHECK} ...")
    goc.call("db", "duplicate_database", master, args.src, DB_CHECK)

    api = log = None
    ket_qua = []
    try:
        ad = Phien(JsonRpc(args.url, DB_CHECK), "admin", pw_admin)
        kiem(ad.uid, "admin không đăng nhập được bản nhân bản")
        # Database mới dựng bằng rebuild_main_db.py chưa có user kỹ thuật portal_api: tạo trên bản nhân bản với
        # đúng nhóm như setup_portal.py và mật khẩu đang ghi trong portal/backend/.env.
        if not ad.sr("res.users", [("login", "=", cfg["ODOO_USER"])], ["id"], context={"active_test": False}):
            kiem(cfg["ODOO_USER"] == PORTAL_API, f"ODOO_USER trong portal/backend/.env là {cfg['ODOO_USER']}")
            nhom = [ad.sr("ir.model.data", [("module", "=", x.split(".")[0]), ("name", "=", x.split(".")[1])],
                          ["res_id"])[0]["res_id"] for x in NHOM_PORTAL_API]
            ad("res.users", "create", {"name": "Portal API (kỹ thuật)", "login": PORTAL_API, "email": EMAIL_MAC_DINH,
                                       "password": cfg["ODOO_PASSWORD"], "groups_id": [(6, 0, nhom)]})
            print(f"Tạo {PORTAL_API} trên {DB_CHECK} (nguồn {args.src} chưa có)")
        # Cấp quyền portal (nếu pl_moc chưa có) và đặt mật khẩu ngẫu nhiên cho 2 khách demo ngay trên bản nhân
        # bản, nên không cần biết mật khẩu thật và không đụng pl_moc.
        for khoa in ("KHACH_SAN", "TAP_HOA"):
            ref = demo[f"PORTAL_DEMO_{khoa}_REF"]
            p = ad.sr("res.partner", [("ref", "=", ref), ("parent_id", "=", False)], ["id", "ref", "email"])
            kiem(p, f"không có khách demo {ref} trên {DB_CHECK}")
            demo[f"PORTAL_DEMO_{khoa}_LOGIN"], demo[f"PORTAL_DEMO_{khoa}_PASSWORD"] = cap_portal(ad, p[0], None)[:2]
        env_api = {
            "PORT": str(CONG), "ODOO_URL": args.url, "ODOO_DB": DB_CHECK, "WEB_DIST": "",
            "LOGIN_RATE_LIMIT": str(GIOI_HAN_LOGIN), "LOGIN_RATE_TTL_SECONDS": "300", "NODE_ENV": "test",
            # ODOO_PASSWORD của script là mật khẩu admin: phải ghi đè bằng user kỹ thuật trong portal/backend/.env.
            "ODOO_USER": cfg["ODOO_USER"], "ODOO_PASSWORD": cfg["ODOO_PASSWORD"],
        }
        api, log = chay_api(env_api)
        c = Check(ad, f"http://127.0.0.1:{CONG}", demo, cfg)
        c.buoc("1. Đăng nhập, 401", c.b1_dang_nhap)
        c.buoc("2. Đặt hàng, body sai 400", c.b2_dat_hang)
        c.buoc("3. Xác nhận, tuyến, giao: trạng thái + lô/HSD", c.b3_giao_hang)
        c.buoc("4. Công nợ = Odoo, PDF", c.b4_cong_no)
        c.buoc("5. Chéo khách → 404", c.b5_cheo_khach)
        c.buoc("6. Giờ đặt, thứ tự danh sách", c.b6_gio_dat)
        c.buoc("7. Trả hàng, giao thiếu", c.b7_tra_hang)
        c.buoc("8. Giới hạn đăng nhập → 429", c.b8_gioi_han)
        ket_qua = c.ket_qua
    finally:
        if api:
            api.terminate()
            api.wait(10)
        if log:
            log.close()
        if args.keep:
            print(f"Giữ {DB_CHECK} (--keep)")
        else:
            goc.call("db", "drop", master, DB_CHECK)
            print(f"Đã xóa {DB_CHECK}")

    print("\n| Bước | Kết quả | Chi tiết |\n|---|---|---|")
    for ten, kq, ct in ket_qua:
        print(f"| {ten} | {kq} | {ct} |")
    sai = [r for r in ket_qua if r[1] != "PASS"]
    if sai or len(ket_qua) < 8:
        sys.exit(1)


if __name__ == "__main__":
    main()
