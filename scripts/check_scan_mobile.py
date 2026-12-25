#!/usr/bin/env python3
"""Chạy thử trang quét trên điện thoại (pl_scan_mobile) trên bản nhân bản của database chính, xong thì xóa bản đó.

Nhân bản pl_moc thành pl_scan_check. Mọi lần quét đi qua đúng API mà trang /scan gọi (POST /scan/api/...), đăng
nhập bằng tài khoản dùng chung của máy quét may_quet_kho, không phải admin:

0. Cấu hình: chạy scripts/setup_barcode.py (lần hai không đổi gì), có tài khoản may_quet_kho. Đăng nhập bằng form
   /web/login thì được chuyển thẳng tới /scan; trang /scan mở được; tài khoản không sửa được đơn bán, đơn mua,
   không vào được kế toán.
1. Nhận hàng: đơn mua 2 thùng. Phiếu hiện trong mục Nhận hàng; quét mã phiếu mở phiếu. Trang gợi ý đúng ô putaway
   trên phiếu; quét ô khác vẫn đi tiếp nhưng có báo "khác ô gợi ý". Quét sản phẩm trước ô bị
   từ chối; ô → sản phẩm → số lô mới → HSD trên bao bì (thiếu thì bị từ chối) → nhập 1 thùng. Hoàn tất: hỏi phần thiếu, chọn tạo phiếu bổ sung.
   Kiểm tra: phiếu done, lô mới 1 thùng ở ô vừa quét, có phiếu bổ sung 1 thùng.
2. Soạn hàng xuất: đơn bán 1 thùng, Odoo giữ lô hạn gần nhất. Trang nhắc đúng ô, lô đang giữ. Quét sản phẩm trước
   ô bị từ chối; ô → sản phẩm → lô khác cùng ô báo "Sai lô", lô không có bị từ chối, chưa ghi gì; quét đúng lô
   thì phiếu được ghi "đã soạn". Kiểm tra: phiếu vẫn Ready, tồn hai lô không đổi, số đã giao vẫn 0, phiếu không còn
   trong danh sách chờ soạn. Giao và Validate do check_warehouse_flow.py kiểm.
3. Kiểm kê: quét sản phẩm trước ô bị từ chối; ô → sản phẩm → lô → số đếm thiếu 2. Kiểm tra: số đếm ghi vào
   quant, tồn chưa đổi (chờ quản lý Áp dụng trên Odoo).

In bảng PASS/FAIL từng bước. Sai điều nào thì in FAIL, mã thoát khác 0.

    python scripts/check_scan_mobile.py
    python scripts/check_scan_mobile.py --keep   # giữ database check để mở /scan xem

Mật khẩu như scripts/check_barcode.py. Mật khẩu của may_quet_kho trên bản nhân bản do script tự sinh.
"""

import argparse
import datetime as dt
import getpass
import http.cookiejar
import json
import os
import re
import secrets
import sys
import urllib.parse
import urllib.request
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

import check_barcode  # noqa: E402
import check_o2c  # noqa: E402
from check_barcode import LO_KHONG_CO, THIEU_KIEM_KE, goi  # noqa: E402
from chung import DB_CHINH, URL, QuanLyDb, ket_noi, kiem  # noqa: E402

DB_CHECK = "pl_scan_check"
MAY_QUET = "may_quet_kho"
LO_MOI = "LSCAN01"


class Bang(check_o2c.Bang):
    BUOC = ["Cấu hình, đăng nhập máy quét", "Nhận hàng: thiếu → phiếu bổ sung", "Soạn hàng: sai lô bị từ chối",
            "Kiểm kê: ghi số đếm, chờ duyệt"]


class KhongTheoChuyen(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):
        return None


class MayQuet:
    """Trình duyệt của máy quét: giữ cookie phiên như Safari."""

    def __init__(self, url, db):
        self.url, self.db = url, db
        self.cookie = http.cookiejar.CookieJar()
        self.mo = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookie))
        self.mo_khong_theo = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookie),
                                                         KhongTheoChuyen)

    def dang_nhap(self, mat_khau):
        """Đăng nhập bằng form /web/login như người dùng, trả về trang được chuyển tới."""
        trang = self.mo.open(f"{self.url}/web/login?db={urllib.parse.quote(self.db)}").read().decode()
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', trang)
        kiem(csrf, "trang đăng nhập không có csrf_token")
        du_lieu = urllib.parse.urlencode({"csrf_token": csrf.group(1), "db": self.db, "login": MAY_QUET,
                                          "password": mat_khau}).encode()
        try:
            r = self.mo_khong_theo.open(f"{self.url}/web/login", du_lieu)
            return f"không chuyển trang ({r.status})"
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303):
                return urllib.parse.urlparse(e.headers["Location"]).path
            raise

    def trang(self, duong):
        return self.mo.open(f"{self.url}{duong}").read().decode()

    def api(self, ten, **params):
        yeu_cau = urllib.request.Request(
            f"{self.url}/scan/api/{ten}",
            json.dumps({"jsonrpc": "2.0", "method": "call", "params": params, "id": 1}).encode(),
            {"Content-Type": "application/json"},
        )
        d = json.loads(self.mo.open(yeu_cau).read())
        kiem("error" not in d, f"/scan/api/{ten} lỗi: {d.get('error', {}).get('data', {}).get('message')}")
        return d["result"]


class ScanMobile(check_barcode.Barcode):
    def __init__(self, od, url, db):
        super().__init__(od, url, db)
        self.mk = secrets.token_urlsafe(12)
        self.may = MayQuet(url, db)

    # ------------------------------------------------------------------ quét qua trang

    def quet(self, ma):
        kq = self.may.api("quet", man_hinh=self.man_hinh, ma=ma)
        if "man_hinh" in kq:
            self.man_hinh = kq["man_hinh"]
        tb = kq.get("loi") or kq.get("thong_bao", {}).get("noi_dung") or (f"{kq['xong']} xong" if "xong" in kq else "")
        print(f"  quét {ma:<15} → {tb} | {kq.get('buoc', {}).get('cau', '')} {kq.get('buoc', {}).get('can', '')}")
        return kq

    def quet_bi_tu_choi(self, ma):
        kq = self.quet(ma)
        kiem(kq.get("loi") or kq.get("thong_bao", {}).get("loai") == "loi", f"quét {ma} phải bị từ chối: {kq}")
        return kq

    def quet_duoc(self, ma):
        kq = self.quet(ma)
        kiem(not kq.get("loi") and kq.get("thong_bao", {}).get("loai") != "loi", f"quét {ma} bị từ chối: {kq}")
        return kq

    # ------------------------------------------------------------------ bước 0

    def buoc_0(self):
        os.environ["MAY_QUET_PASSWORD"] = self.mk
        ket_qua = super().buoc_0()
        nguoi = self.od.search_read("res.users", [("login", "=", MAY_QUET)], ["groups_id"])
        kiem(nguoi, f"setup_barcode.py không tạo tài khoản {MAY_QUET}")
        di_toi = self.may.dang_nhap(self.mk)
        print(f"  {MAY_QUET} đăng nhập form /web/login → {di_toi}")
        kiem(di_toi == "/scan", f"đăng nhập xong phải vào /scan, đang vào {di_toi}")
        html = self.may.trang("/scan")
        kiem('id="camera"' in html and "zxing-library" in html, "trang /scan không có camera")
        tq = self.may.api("tong_quan")
        print(f"  /scan: {tq}")
        may_rpc = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/object", allow_none=True)
        uid = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/common").authenticate(self.db, MAY_QUET, self.mk, {})
        # Quyền kho chuẩn của Odoo cho đọc đơn bán, đơn mua (phiếu kho trỏ tới đơn), không cho sửa; không vào kế toán.
        thu = [("sale.order", "write", [[], {"note": "x"}]), ("purchase.order", "write", [[], {"notes": "x"}]),
               ("sale.order", "create", [{}]), ("account.move", "search", [[]])]
        cam = []
        for model, ham, tham_so in thu:
            if ham == "write":
                ids = self.od(model, "search", [], limit=1)
                if not ids and model == "purchase.order":  # bản nhân bản chưa có đơn mua: admin tạo một đơn nháp
                    ncc = self.od.search_read("res.partner", [("ref", "=", check_barcode.NCC)], ["id"])
                    ids = [self.od(model, "create", {"partner_id": ncc[0]["id"]})]
                kiem(ids, f"không có {model} nào để thử quyền sửa")
                tham_so = [ids, tham_so[1]]
            try:
                may_rpc.execute_kw(self.db, uid, self.mk, model, ham, tham_so)
            except xmlrpc.client.Fault as e:
                if any(t in e.faultString for t in ("AccessError", "not allowed", "access to")):
                    cam.append(f"{model}.{ham}")
                    continue
                raise
        print(f"  {MAY_QUET} bị chặn: {cam}")
        kiem(len(cam) == len(thu), f"{MAY_QUET} chỉ bị chặn {cam}, cần chặn cả {[f'{m}.{h}' for m, h, _ in thu]}")
        return f"{ket_qua}; {MAY_QUET} đăng nhập → /scan; không sửa được đơn bán, đơn mua, không vào kế toán"

    # ------------------------------------------------------------------ bước 1

    def buoc_1(self):
        od, sp, may = self.od, self.sp, self.may
        sl = sp["n"]
        ncc = od.search_read("res.partner", [("ref", "=", check_barcode.NCC), ("parent_id", "=", False)], ["name"])
        kiem(ncc, f"không có nhà cung cấp {check_barcode.NCC}")
        po = od("purchase.order", "create", {"partner_id": ncc[0]["id"],
                                             "order_line": [(0, 0, {"product_id": sp["id"], "product_qty": 2 * sl})]})
        goi(od, "purchase.order", "button_confirm", [po])
        don = od("purchase.order", "read", [po], fields=["name", "picking_ids"])[0]
        pick = don["picking_ids"][0]
        phieu = od("stock.picking", "read", [pick], fields=["name"])[0]["name"]

        ds = may.api("danh_sach", loai="nhap")
        kiem(any(p["ten"] == phieu for p in ds), f"{phieu} không có trong mục Nhận hàng")
        kq = may.api("mo_phieu", ma=phieu)
        kiem(not kq.get("loi"), f"quét mã phiếu {phieu}: {kq.get('loi')}")
        self.man_hinh = kq["man_hinh"]
        print(f"  {don['name']}, quét mã phiếu {phieu} → mở, nhắc: {kq['buoc']['cau']}")

        # Ô gợi ý phải đúng ô putaway mà Odoo ghi trên phiếu; quét ô khác vẫn được nhưng phải báo, ở cả bước sau.
        ke_hoach = od.search_read("stock.move.line", [("picking_id", "=", pick)], ["location_dest_id"])
        o_goi_y = od("stock.location", "read", [ke_hoach[0]["location_dest_id"][0]], fields=["name", "barcode"])[0]
        kiem(kq["buoc"]["can"] == kq["dong"][0]["o_goi_y"] == o_goi_y["name"] and not kq["khac_o"],
             f"trước khi quét ô phải gợi ý {o_goi_y['name']}: {kq['buoc']}, {kq['dong']}")
        self.quet_bi_tu_choi(sp["barcode"])
        ton_kho = od("stock.picking", "read", [pick], fields=["location_dest_id"])[0]["location_dest_id"][0]
        o_khac = od.search_read("stock.location", [("id", "child_of", ton_kho), ("barcode", "!=", False),
                                                   ("id", "!=", o_goi_y["id"]), ("child_ids", "=", False)],
                                ["name", "barcode"])[0]
        bao = f"Ô {o_khac['name']} khác ô gợi ý {o_goi_y['name']}"
        kq = self.quet_duoc(o_khac["barcode"])
        kiem(kq["khac_o"] == bao and kq["thong_bao"] == {"loai": "luu_y", "noi_dung": bao},
             f"quét ô khác gợi ý phải báo rõ: {kq['khac_o']}, {kq['thong_bao']}")
        kq = self.quet_duoc(sp["barcode"])
        kiem(kq["khac_o"] == bao and kq["dang_quet"]["o_dich"] == o_khac["name"],
             f"ô khác gợi ý vẫn phải đi tiếp được và còn báo: {kq['khac_o']}, {kq['dang_quet']}")
        kq = may.api("lam_lai", man_hinh=self.man_hinh)
        kiem(kq["buoc"]["can"] == o_goi_y["name"] and not kq["khac_o"], f"quét lại từ đầu phải gợi ý lại: {kq['buoc']}")

        kq = self.quet_duoc(o_goi_y["barcode"])
        kiem(not kq["khac_o"] and kq["thong_bao"]["loai"] == "ok", f"quét đúng ô gợi ý không được báo khác: {kq['khac_o']}")
        self.quet_duoc(sp["barcode"])
        kq = self.quet_duoc(LO_MOI)
        kiem(kq["buoc"]["nhap_so_luong"] and kq["dang_quet"]["lo"] == LO_MOI,
             f"sau khi quét lô mới phải nhắc nhập số lượng: {kq['buoc']}, {kq['dang_quet']}")
        kiem(kq["goi_y_sl"] == 2 * sl, f"gợi ý số lượng {kq['goi_y_sl']}, cần {2 * sl:g}")
        kiem(kq["han"] == {"nhap": True}, f"lô mới phải có ô nhập HSD: {kq['han']}")
        kq = may.api("so_luong", man_hinh=self.man_hinh, so_luong=sl)
        kiem("HSD" in kq.get("loi", ""), f"lô mới thiếu HSD phải bị từ chối: {kq}")
        tong = od("product.product", "read", [sp["id"]], fields=["expiration_time"])[0]["expiration_time"]
        han = (dt.date.today() + dt.timedelta(days=int(tong * 0.9))).isoformat()
        kq = may.api("so_luong", man_hinh=self.man_hinh, so_luong=sl, han_dung=han)
        kiem(not kq.get("loi") and "xong" not in kq and kq["dong"][0]["da"] == sl,
             f"nhận 1 thùng: {kq.get('loi') or kq.get('dong')}")
        print(f"  nhận {sl:g}: dòng {kq['dong'][0]['da']} / {kq['dong'][0]['can']}")

        kq = may.api("hoan_tat", man_hinh=self.man_hinh)
        kiem(kq.get("hoi_bo_sung"), f"hoàn tất khi thiếu phải hỏi phiếu bổ sung: {kq}")
        kq = may.api("hoan_tat", man_hinh=self.man_hinh, phieu_bo_sung=True)
        kiem(kq.get("xong") == phieu and kq.get("bo_sung"), f"hoàn tất có phiếu bổ sung: {kq}")
        print(f"  hoàn tất: {kq}")

        tt = od("stock.picking", "read", [pick], fields=["state"])[0]["state"]
        kiem(tt == "done", f"{phieu} đang {tt}")
        bo = od.search_read("stock.picking", [("name", "=", kq["bo_sung"])], ["state", "move_ids"])
        con = sum(m["product_uom_qty"] for m in od("stock.move", "read", bo[0]["move_ids"], fields=["product_uom_qty"]))
        kiem(bo[0]["state"] == "assigned" and con == sl, f"phiếu bổ sung {kq['bo_sung']}: {bo[0]['state']}, {con:g}")
        lo = od.search_read("stock.lot", [("name", "=", LO_MOI), ("product_id", "=", sp["id"])], ["expiration_date"])
        luu = lo and lo[0]["expiration_date"] and dt.datetime.fromisoformat(lo[0]["expiration_date"]) + dt.timedelta(hours=7)
        kiem(luu and luu.date().isoformat() == han, f"lô {LO_MOI}: {lo}, cần HSD {han}")
        kiem(o_goi_y["id"] == sp["o"]["id"], f"ô gợi ý {o_goi_y['name']}, tồn đang ở {sp['o']['complete_name']}")
        ton = self.ton_lo(lo[0]["id"], sp["o"]["id"])
        kiem(ton == sl, f"lô {LO_MOI} ở {sp['o']['complete_name']}: {ton:g}, cần {sl:g}")
        return (f"{don['name']} 2 thùng, quét {phieu}: {sp['o']['barcode']} → {sp['barcode']} → {LO_MOI} → HSD {han} → {sl:g}; "
                f"thiếu 1 thùng sang {kq['bo_sung']}")

    # ------------------------------------------------------------------ bước 2

    def buoc_2(self):
        od, sp, may = self.od, self.sp, self.may
        sl = sp["n"]
        kh = od.search_read("res.partner", [("customer_rank", ">", 0), ("parent_id", "=", False),
                                            ("pl_min_shelf_life_pct", ">", 0)],
                            ["name"], order="pl_min_shelf_life_pct asc, id")
        so = od("sale.order", "create", {"partner_id": kh[0]["id"],
                                         "order_line": [(0, 0, {"product_id": sp["id"], "product_uom_qty": sl})]})
        goi(od, "sale.order", "action_confirm", [so])
        don = od("sale.order", "read", [so], fields=["name", "picking_ids"])[0]
        pick = don["picking_ids"][0]
        phieu = od("stock.picking", "read", [pick], fields=["name"])[0]["name"]
        giu = od.search_read("stock.move.line", [("picking_id", "=", pick)], ["location_id", "lot_id"])
        kiem(len(giu) == 1, f"{phieu} giữ {giu}")
        lo_o = self.lo_trong_o(sp["id"], giu[0]["location_id"][0])
        lo_giu = next(lo for lo in lo_o if lo["lot_id"] == giu[0]["lot_id"][0])
        lo_sai = next(lo for lo in lo_o if lo["lot_id"] != lo_giu["lot_id"])
        ton_giu, ton_sai = self.ton_lo(lo_giu["lot_id"], sp["o"]["id"]), self.ton_lo(lo_sai["lot_id"], sp["o"]["id"])

        ds = may.api("danh_sach", loai="xuat")
        p = next((p for p in ds if p["ten"] == phieu), None)
        kiem(p, f"{phieu} không có trong mục Soạn hàng xuất")
        hen = od("stock.picking", "read", [pick], fields=["scheduled_date"])[0]["scheduled_date"]
        gio_vn = (dt.datetime.fromisoformat(hen) + dt.timedelta(hours=7)).strftime("%d/%m %H:%M")
        kiem(p["ngay"] == gio_vn, f"{phieu} hẹn {gio_vn} giờ Việt Nam, trang hiện {p['ngay']}")
        kq = may.api("mo_phieu", picking_id=p["id"])
        kiem(not kq.get("loi"), f"mở {phieu}: {kq.get('loi')}")
        self.man_hinh = kq["man_hinh"]
        print(f"  {don['name']}, chọn {phieu} → nhắc: {kq['buoc']['cau']} {kq['buoc']['can']}")
        kiem(kq["buoc"]["can"] == sp["o"]["complete_name"].split("/")[-1], f"phải nhắc ô {sp['o']['complete_name']}")

        self.quet_bi_tu_choi(sp["barcode"])
        self.quet_duoc(sp["o"]["barcode"])
        kq = self.quet_duoc(sp["barcode"])
        kiem(kq["buoc"]["can"] == lo_giu["name"], f"phải nhắc lô FEFO {lo_giu['name']}, đang {kq['buoc']}")
        kq = self.quet_bi_tu_choi(lo_sai["name"])
        kiem("Sai lô" in kq["thong_bao"]["noi_dung"], f"quét lô {lo_sai['name']} phải báo Sai lô: {kq['thong_bao']}")
        kiem("số lô" in kq["buoc"]["cau"] and kq["buoc"]["can"] == lo_giu["name"],
             f"sai lô thì phải nhắc quét lại số lô {lo_giu['name']}, đang {kq['buoc']}")
        self.quet_bi_tu_choi(LO_KHONG_CO)
        picked = od.search_read("stock.move.line", [("picking_id", "=", pick), ("qty_picked", ">", 0)], ["lot_id"])
        kiem(not picked, f"sau khi quét nhầm lô, phiếu đã ghi {picked}")
        kq = self.quet_duoc(lo_giu["name"])
        kiem(kq.get("xong") == phieu and kq.get("da_soan") and not kq["thieu"],
             f"quét đúng lô, lấy đủ thì phiếu phải được ghi đã soạn: {kq}")
        tt = od("stock.picking", "read", [pick], fields=["state", "pl_pick_state"])[0]
        kiem(tt["state"] == "assigned" and tt["pl_pick_state"] == "picked", f"{phieu} đang {tt}")
        kiem(not any(p["ten"] == phieu for p in may.api("danh_sach", loai="xuat")), f"{phieu} đã soạn mà còn chờ soạn")
        giao = od.search_read("sale.order.line", [("order_id", "=", so)], ["qty_delivered"])[0]["qty_delivered"]
        kiem(giao == 0, f"soạn xong đã ghi giao {giao:g}")
        sau_giu, sau_sai = self.ton_lo(lo_giu["lot_id"], sp["o"]["id"]), self.ton_lo(lo_sai["lot_id"], sp["o"]["id"])
        kiem(sau_giu == ton_giu and sau_sai == ton_sai,
             f"soạn chưa được trừ tồn: lô {lo_giu['name']} {ton_giu:g} → {sau_giu:g}, lô {lo_sai['name']} {ton_sai:g} → {sau_sai:g}")
        return (f"{don['name']}, {phieu}: nhắc {lo_giu['name']}; {lo_sai['name']} báo Sai lô, {LO_KHONG_CO} bị từ "
                f"chối; quét {lo_giu['name']} → đã soạn, tồn chưa đổi")

    # ------------------------------------------------------------------ bước 3

    def buoc_3(self):
        od, sp, may = self.od, self.sp, self.may
        lo = self.lo_trong_o(sp["id"], sp["o"]["id"])[-1]
        ton = self.ton_lo(lo["lot_id"], sp["o"]["id"])
        dem = ton - THIEU_KIEM_KE
        kq = may.api("mo_kiem_ke")
        kiem(not kq.get("loi"), f"mở kiểm kê: {kq.get('loi')}")
        self.man_hinh = kq["man_hinh"]
        self.quet_bi_tu_choi(sp["barcode"])
        self.quet_duoc(sp["o"]["barcode"])
        self.quet_duoc(sp["barcode"])
        kq = self.quet_duoc(lo["name"])
        kiem(kq["buoc"]["nhap_so_luong"], f"sau khi quét lô phải nhắc nhập số đếm: {kq['buoc']}")
        kq = may.api("so_luong", man_hinh=self.man_hinh, so_luong=dem)
        kiem(not kq.get("loi"), f"ghi số đếm: {kq.get('loi')}")
        dong = [q for q in kq["da_dem"] if q["lo"] == lo["name"]]
        kiem(dong and dong[0]["dem"] == dem, f"danh sách đã đếm: {kq['da_dem']}")
        kiem(kq["dang_quet"]["o"] and not kq["dang_quet"]["lo"], f"ô giữ nguyên, lô xóa để đếm tiếp: {kq['dang_quet']}")
        q = od.search_read("stock.quant", [("lot_id", "=", lo["lot_id"]), ("location_id", "=", sp["o"]["id"])],
                           ["inventory_quantity", "inventory_quantity_set", "quantity"])
        kiem(q[0]["inventory_quantity_set"] and q[0]["inventory_quantity"] == dem and q[0]["quantity"] == ton,
             f"quant lô {lo['name']}: {q}, cần số đếm {dem:g}, tồn vẫn {ton:g}")
        print(f"  ghi số đếm {dem:g} cho lô {lo['name']}, tồn vẫn {ton:g} (chờ Áp dụng)")
        return f"{sp['o']['barcode']} → {sp['barcode']} → {lo['name']}: đếm {dem:g}, tồn {ton:g} chờ Áp dụng"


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

    url = args.url.rstrip("/")
    ql = QuanLyDb(url)
    if not os.environ.get("ODOO_PASSWORD"):
        os.environ["ODOO_PASSWORD"] = getpass.getpass("Mật khẩu Odoo của admin: ")
    ql.xoa(args.db)
    ql.nhan_ban(args.src, args.db)
    print(f"Đã nhân bản {args.src} thành {args.db}")
    bang = Bang()
    try:
        ScanMobile(ket_noi(url, args.db), url, args.db).chay(bang)
    finally:
        bang.in_ra()
        if args.keep:
            print(f"\nGiữ database {args.db}")
        else:
            ql.xoa(args.db)
            print(f"\nĐã xóa {args.db}")
    print("PASS: trang quét nhận hàng có phiếu bổ sung, soạn hàng từ chối quét nhầm lô và không trừ tồn, kiểm kê ghi số đếm")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        sys.exit(f"FAIL: {e}")
    except xmlrpc.client.Fault as e:
        sys.exit(f"Lỗi từ Odoo: {check_o2c.loi_odoo(e)}")
    except (ConnectionError, OSError) as e:
        sys.exit(f"Không kết nối được Odoo: {e}. Kiểm tra docker compose ps và --url")
