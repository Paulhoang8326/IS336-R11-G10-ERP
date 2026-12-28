#!/usr/bin/env python3
"""Kiểm luồng kho theo đúng vai trò trên bản nhân bản của database chính: soạn → giao → Validate, nhận có HSD,
kiểm kê. Xong thì xóa bản nhân bản.

Mỗi thao tác chạy bằng tài khoản của vai trò đó (mật khẩu ngẫu nhiên, chỉ đặt trên bản nhân bản): máy quét gọi đúng
API của trang /scan, các vai còn lại gọi XML-RPC cùng hàm với nút trên Odoo. Hai sản phẩm thử, hạn dùng 100 ngày,
do script tạo nên số lượng và lô không phụ thuộc seed.

1. Nhận hàng qua /scan: lô mới thiếu HSD bị từ chối; lô còn dưới 70% phải xác nhận; lô hết hạn không nhận; lô đã có
   hiện HSD đang lưu, không ghi đè. Hai lô có HSD khác nhau, lô hết hạn trước được nhập sau. Thủ kho Validate được
   phiếu nhập và phiếu trả nhà cung cấp.
2. Đặt 10, soạn 10, khách nhận 8, No Backorder: soạn xong tồn, số đã giao chưa đổi, phiếu còn trong chuyến và Batch
   Transfer, không hiện lại ở /scan; điều phối ghi 8 rồi Validate thì tồn trừ 8, không backorder, hóa đơn 8.
   Phiếu giữ lô hết hạn trước dù lô đó nhập sau.
3. Soạn thiếu, giao có backorder: 12 = 4 lô A + 8 lô B, chỉ lấy được lô A. Phiếu báo thiếu ở /scan và Odoo, hàng
   mới về không tự giữ thêm; giao 4 đúng lô A, backorder 8 đúng lô B.
4. Các trường hợp dễ sai: soạn dở không Validate được; mở lại phiếu thiếu để lấy tiếp; đơn tăng số lượng sau khi
   soạn thì phiếu lại thành thiếu; khách không nhận một mặt hàng; Pick Again trả phiếu về danh sách chờ soạn.
5. Quyền Validate phiếu giao khách: máy quét, thủ kho, NV mua hàng bị từ chối ở mọi đường gọi (nút, hộp thoại
   backorder, cả Batch Transfer, ghi thẳng trạng thái); quản lý kho và điều phối được.
6. Quyền Apply kiểm kê: máy quét, thủ kho ghi được số đếm, bị từ chối khi Apply ở mọi đường gọi; quản lý kho được.
7. Hai máy quét mở cùng một phiếu: máy sau không báo xong khống, bấm cùng lúc không ghi trùng, chỉ một lần "đã soạn".
8. Giao không thành công: phiếu rời chuyến, vẫn giữ hàng đã soạn, kế hoạch mới lấy lại được; thủ kho không bấm được.
9. Số lượng: đơn mua, đơn bán số âm hoặc bằng 0 bị chặn; nhận quá số đặt bị chặn, kể cả nhận nhiều lần.

    python scripts/check_warehouse_flow.py
    python scripts/check_warehouse_flow.py --keep   # giữ pl_warehouse_check để xem trên giao diện

Mật khẩu như scripts/seminar3. Sai điều nào thì in FAIL, mã thoát khác 0.
"""

import argparse
import datetime as dt
import getpass
import os
import secrets
import sys
import xmlrpc.client
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

import check_o2c  # noqa: E402
import setup_roles  # noqa: E402
from check_scan_mobile import MAY_QUET, MayQuet  # noqa: E402
from chung import DB_CHINH, URL, Odoo, QuanLyDb, goi, ket_noi, kiem  # noqa: E402
from setup_purchase import NV_MUA  # noqa: E402

DB_CHECK = "pl_warehouse_check"
HAN = 100  # tổng hạn dùng của sản phẩm thử (ngày): % còn lại bằng số ngày còn lại
O_KE = "A-01-1"
THU_KHO, DIEU_PHOI, QUAN_LY = setup_roles.THU_KHO, setup_roles.DIEU_PHOI, setup_roles.QUAN_LY_KHO


class Bang(check_o2c.Bang):
    BUOC = ["Tài khoản, sản phẩm thử", "Nhận hàng có HSD", "Đặt 10, soạn 10, nhận 8", "Soạn thiếu, giao có backorder",
            "Trường hợp dễ sai", "Quyền Validate phiếu giao", "Quyền Apply kiểm kê", "Hai máy quét một phiếu", "Giao không thành công",
            "Số âm, nhận quá số đặt"]


class Kho:
    def __init__(self, od, url, db):
        self.od, self.url, self.db, self.u = od, url, db, {}
        self.may = MayQuet(url, db)
        self.hom_nay = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=7)).date()

    # ------------------------------------------------------------------ dùng chung

    def ngay(self, n):
        return (self.hom_nay + dt.timedelta(days=n)).isoformat()

    def doc(self, model, i, *truong):
        return self.od(model, "read", [i], fields=list(truong))[0]

    def chan(self, viec, ham, chua="Only"):
        try:
            kq = ham()
        except xmlrpc.client.Fault as e:
            kiem(chua in e.faultString or "not allowed" in e.faultString, f"{viec}: lỗi khác: {e.faultString[-300:]}")
            print(f"  chặn đúng: {viec}")
            return
        kiem(False, f"{viec}: phải bị từ chối, lại được: {kq}")

    def ton(self, sp, lo=None):
        dk = [("product_id", "=", sp["id"]), ("location_id.usage", "=", "internal")]
        if lo:
            dk.append(("lot_id.name", "=", lo))
        return sum(q["quantity"] for q in self.od.search_read("stock.quant", dk, ["quantity"]))

    def don(self, *dong):
        so = self.od("sale.order", "create", {
            "partner_id": self.khach, "order_line": [(0, 0, {"product_id": sp["id"], "product_uom_qty": sl, "price_unit": 1000})
                                                      for sp, sl in dong]})
        goi(self.od, "sale.order", "action_confirm", [so])
        return so, self.doc("sale.order", so, "picking_ids")["picking_ids"][0]

    def dong_phieu(self, pick):
        return {(ml["lot_id"][1] if ml["lot_id"] else "", ml["product_id"][0]): (ml["quantity"], ml["qty_picked"])
                for ml in self.od.search_read("stock.move.line", [("picking_id", "=", pick)],
                                              ["lot_id", "product_id", "quantity", "qty_picked"])}

    def quet(self, *cac_ma, loi=None):
        kq = None
        for ma in cac_ma:
            kq = self.may.api("quet", man_hinh=self.mh, ma=ma)
            self.mh = kq.get("man_hinh", self.mh)
            sai = kq.get("loi") or (kq.get("thong_bao") or {}).get("loai") == "loi"
            kiem(bool(sai) == bool(loi), f"quét {ma}: {kq.get('loi') or kq.get('thong_bao')}")
            if kq.get("xong"):  # ô chỉ có một lô thì quét sản phẩm là đủ, không hỏi số lô
                break
        return kq

    def mo(self, pick):
        kq = self.may.api("mo_phieu", picking_id=pick)
        kiem(not kq.get("loi"), f"mở phiếu: {kq.get('loi')}")
        self.mh = kq["man_hinh"]
        return kq

    def soan(self, pick, chi_lo=None):
        """Soạn theo lô Odoo đang giữ; chi_lo: chỉ lấy lô này. Trả lời của lần quét cuối."""
        self.mo(pick)
        kq = None
        for ml in self.od.search_read("stock.move.line", [("picking_id", "=", pick)], ["lot_id", "product_id"], order="id"):
            if chi_lo and ml["lot_id"][1] != chi_lo:
                continue
            sp = next(s for s in (self.a, self.b) if s["id"] == ml["product_id"][0])
            kq = self.quet(O_KE, sp["barcode"], ml["lot_id"][1])
        return kq

    def trong_ds(self, pick):
        return next((p for p in self.may.api("danh_sach", loai="xuat") if p["id"] == pick), None)

    def validate(self, od, pick, backorder=None):
        """Nút Validate; có hộp thoại backorder thì trả lời theo backorder (None: không được hỏi)."""
        kq = goi(od, "stock.picking", "button_validate", [pick])
        hoi = isinstance(kq, dict) and kq.get("res_model") == "stock.backorder.confirmation"
        kiem(hoi == (backorder is not None), f"hỏi backorder = {hoi}: {kq}")
        if hoi:
            ctx = dict(kq["context"], button_validate_picking_ids=[pick])
            w = od("stock.backorder.confirmation", "create", {"pick_ids": [(4, pick)]}, context=ctx)
            goi(od, "stock.backorder.confirmation", "process" if backorder else "process_cancel_backorder", [w], context=ctx)
        kiem(self.doc("stock.picking", pick, "state")["state"] == "done", "phiếu chưa done")

    def ghi_nhan(self, od, pick, sp, sl):
        """Điều phối sửa Quantity của dòng hàng trên form phiếu bằng số khách thực nhận."""
        m = od.search_read("stock.move", [("picking_id", "=", pick), ("product_id", "=", sp["id"])], ["id"])[0]["id"]
        od("stock.move", "write", [m], {"quantity": sl})

    def nhap(self, sp, lo, sl, han, dong_y=False):
        """Mua và nhận một lô qua /scan. Trả về id phiếu nhập."""
        pick = self.phieu_nhap(sp, sl)
        self.mo(pick)
        self.quet(O_KE, sp["barcode"], lo)
        kq = self.may.api("so_luong", man_hinh=self.mh, so_luong=sl, han_dung=han, dong_y_han=dong_y)
        kiem(kq.get("xong"), f"nhận lô {lo}: {kq}")
        return pick

    def phieu_nhap(self, sp, sl):
        po = self.od("purchase.order", "create", {"partner_id": self.ncc, "order_line": [
            (0, 0, {"product_id": sp["id"], "product_qty": sl, "price_unit": 500})]})
        goi(self.od, "purchase.order", "button_confirm", [po])
        return self.doc("purchase.order", po, "picking_ids")["picking_ids"][0]

    def han_lo(self, lo):
        r = self.od.search_read("stock.lot", [("name", "=", lo)], ["expiration_date"])[0]["expiration_date"]
        return (dt.datetime.fromisoformat(r) + dt.timedelta(hours=7)).date().isoformat()

    # ------------------------------------------------------------------ bước

    def buoc_0(self):
        od = self.od
        for login in setup_roles.TAI_KHOAN:
            setup_roles.tai_khoan(od, self.url, self.db, login)
        for login in (*setup_roles.TAI_KHOAN, NV_MUA, MAY_QUET):
            u = od("res.users", "search", [("login", "=", login)])
            kiem(u, f"không có tài khoản {login}")
            mk = secrets.token_urlsafe(16)
            od("res.users", "write", u, {"password": mk})
            self.u[login] = Odoo(self.url, self.db, login, mk)
            if login == MAY_QUET:
                self.mk_may = mk
                kiem(self.may.dang_nhap(mk) == "/scan", f"{MAY_QUET} không vào được /scan")
        nhom = od.search_read("product.category", [("removal_strategy_id.method", "=", "fefo")], ["id"])[0]["id"]
        for ten, ma in (("a", "2999999999017"), ("b", "2999999999024")):
            i = od("product.product", "create", {
                "name": f"Hàng thử {ten.upper()}", "default_code": f"THU-{ten.upper()}", "barcode": ma, "is_storable": True,
                "tracking": "lot", "use_expiration_date": True, "expiration_time": HAN, "categ_id": nhom, "weight": 0.5,
                "invoice_policy": "delivery", "purchase_method": "receive", "taxes_id": [(5,)], "supplier_taxes_id": [(5,)]})
            setattr(self, ten, {"id": i, "barcode": ma})
        self.khach = od.search_read("res.partner", [("customer_rank", ">", 0), ("pl_min_shelf_life_pct", "=", 30),
                                                    ("partner_latitude", "!=", 0), ("parent_id", "=", False)], ["id"], order="id")[0]["id"]
        self.ncc = od.search_read("res.partner", [("ref", "=", "NCC01")], ["id"])[0]["id"]
        return f"{len(self.u)} tài khoản; 2 sản phẩm thử hạn {HAN} ngày"

    def buoc_1(self):
        od, a, api = self.od, self.a, self.may.api
        pick = self.phieu_nhap(a, 20)
        self.mo(pick)
        kq = self.quet(O_KE, a["barcode"], "LMUON")
        kiem(kq["han"] == {"nhap": True}, f"lô mới phải có ô nhập HSD: {kq['han']}")
        kq = api("so_luong", man_hinh=self.mh, so_luong=20)
        kiem("HSD" in kq.get("loi", ""), f"thiếu HSD phải bị từ chối: {kq}")
        kq = api("so_luong", man_hinh=self.mh, so_luong=20, han_dung=self.ngay(0))
        kiem("hết hạn" in kq.get("loi", ""), f"lô hết hạn phải bị từ chối: {kq}")
        kq = api("so_luong", man_hinh=self.mh, so_luong=20, han_dung=self.ngay(69))
        kiem(kq.get("hoi_han", {}).get("loai") == "thap" and "69%" in kq["hoi_han"]["noi_dung"], f"69% phải cảnh báo: {kq}")
        kq2 = api("so_luong", man_hinh=self.mh, so_luong=20, han_dung=self.ngay(465))
        kiem(kq2.get("hoi_han", {}).get("loai") == "dai", f"gõ nhầm năm phải hỏi lại: {kq2}")
        kiem(self.ton(a) == 0 and self.doc("stock.picking", pick, "state")["state"] == "assigned", "chưa đồng ý mà đã ghi")
        print(f"  cảnh báo: {kq['hoi_han']['noi_dung']}")
        # Lô hết hạn sau, nhập trước.
        kq = api("so_luong", man_hinh=self.mh, so_luong=20, han_dung=self.ngay(95))
        kiem(kq.get("xong"), f"HSD 95% phải nhận được: {kq}")
        kiem(self.han_lo("LMUON") == self.ngay(95), f"HSD lô LMUON lưu {self.han_lo('LMUON')}, nhập {self.ngay(95)}")
        # Lô hết hạn trước, nhập sau; còn 60% nên phải xác nhận.
        p2 = self.nhap(a, "LSOM", 4, self.ngay(60), dong_y=True)
        kiem(self.han_lo("LSOM") == self.ngay(60), "HSD lô LSOM sai")
        ghi = od.search_read("mail.message", [("model", "=", "stock.picking"), ("res_id", "=", p2)], ["body"])
        kiem(any("60%" in m["body"] and "vẫn nhận" in m["body"] for m in ghi), "phiếu nhập phải ghi lại việc vẫn nhận lô thấp hạn")
        # Lô đã có: hiện HSD, không ghi đè.
        p3 = self.phieu_nhap(a, 6)
        self.mo(p3)
        kq = self.quet(O_KE, a["barcode"], "LMUON")
        kiem(kq["han"]["nhap"] is False and kq["han"]["pct"] == 95, f"lô đã có phải hiện HSD đang lưu: {kq['han']}")
        kq = api("so_luong", man_hinh=self.mh, so_luong=6, han_dung=self.ngay(80))
        kiem("không ghi đè" in kq.get("loi", ""), f"HSD khác của lô đã có phải bị từ chối: {kq}")
        kq = api("so_luong", man_hinh=self.mh, so_luong=6)
        kiem(kq.get("xong") and self.han_lo("LMUON") == self.ngay(95), f"nhận thêm lô cũ: {kq}")
        self.nhap(self.b, "LB", 30, self.ngay(90))
        # Thủ kho Validate phiếu nhập trên Odoo, rồi phiếu trả nhà cung cấp.
        tk = self.u[THU_KHO]
        p4 = self.phieu_nhap(self.b, 5)
        ml = od.search_read("stock.move.line", [("picking_id", "=", p4)], ["id"])[0]["id"]
        tk("stock.move.line", "write", [ml], {"lot_name": "LB2", "quantity": 5, "picked": True})
        self.validate(tk, p4)
        w = tk("stock.return.picking", "create", {"picking_id": p4}, context={"active_id": p4, "active_model": "stock.picking"})
        d = tk.search_read("stock.return.picking.line", [("wizard_id", "=", w)], ["id"])[0]["id"]
        tk("stock.return.picking.line", "write", [d], {"quantity": 5})
        goi(tk, "stock.return.picking", "action_create_returns", [w])
        tra = od.search_read("stock.picking", [("return_id", "=", p4)], ["id"])[0]["id"]
        self.validate(tk, tra)
        kiem(self.ton(self.b, "LB2") == 0, "trả NCC xong lô LB2 phải hết")
        return "LMUON 26 (95%), LSOM 4 (60%, xác nhận); thiếu HSD, hết hạn, ghi đè đều bị từ chối; thủ kho Validate phiếu nhập, trả NCC"

    def ke_hoach(self, pick):
        """Điều phối lập và xác nhận kế hoạch có phiếu này. Trả (chuyến, batch) của phiếu."""
        dp = self.u[DIEU_PHOI]
        ngay = (self.hom_nay + dt.timedelta(days=1)).isoformat()
        kho = self.od.search_read("stock.warehouse", [("code", "=", "PL")], ["id"])[0]["id"]
        plan = dp("pl.delivery.plan", "create", {"date": ngay, "warehouse_id": kho})
        goi(dp, "pl.delivery.plan", "action_compute_routes", [plan])
        goi(dp, "pl.delivery.plan", "action_confirm", [plan])
        return self.chuyen(pick)

    def chuyen(self, pick):
        p = self.doc("stock.picking", pick, "pl_trip_id", "batch_id")
        return (p["pl_trip_id"] and p["pl_trip_id"][1], p["batch_id"] and p["batch_id"][1])

    def buoc_2(self):
        od, a, dp = self.od, self.a, self.u[DIEU_PHOI]
        # Ưu tiên lô hết hạn trước: 10 = 4 LSOM (nhập sau) + 6 LMUON.
        so, pick = self.don((a, 10))
        kiem({k[0]: v[0] for k, v in self.dong_phieu(pick).items()} == {"LSOM": 4, "LMUON": 6}, f"FEFO: {self.dong_phieu(pick)}")
        ton, truoc = self.ton(a), self.ke_hoach(pick)
        kiem(all(truoc), f"phiếu phải có chuyến và batch: {truoc}")
        kq = self.soan(pick)
        kiem(kq.get("da_soan") and not kq["thieu"], f"soạn đủ phải báo đã soạn: {kq}")
        p = self.doc("stock.picking", pick, "state", "pl_pick_state", "pl_pick_user_id")
        kiem(p["state"] == "assigned" and p["pl_pick_state"] == "picked", f"soạn xong: {p}")
        d = od.search_read("sale.order.line", [("order_id", "=", so)], ["qty_delivered"])[0]["qty_delivered"]
        kiem(self.ton(a) == ton and d == 0, f"soạn xong tồn {self.ton(a)} (trước {ton}), đã giao {d}")
        kiem(self.chuyen(pick) == truoc, f"soạn xong mất chuyến/batch: {self.chuyen(pick)}, trước {truoc}")
        kiem(not self.trong_ds(pick), "phiếu đã soạn vẫn hiện trong danh sách chờ soạn")
        kiem("đã soạn" in self.may.api("mo_phieu", picking_id=pick).get("loi", ""), "mở lại phiếu đã soạn phải báo")
        print(f"  soạn xong: {p['pl_pick_state']}, tồn {ton:g} không đổi, đã giao 0, {truoc}")

        self.ghi_nhan(dp, pick, a, 8)
        self.validate(dp, pick, backorder=False)
        d = od.search_read("sale.order.line", [("order_id", "=", so)], ["qty_delivered"])[0]["qty_delivered"]
        kiem(self.ton(a) == ton - 8 and d == 8, f"giao 8: tồn {ton:g} → {self.ton(a):g}, đã giao {d:g}")
        kiem(not od("stock.picking", "search_count", [("backorder_id", "=", pick)]), "No Backorder mà vẫn có phiếu bổ sung")
        w = od("sale.advance.payment.inv", "create", {"advance_payment_method": "delivered", "sale_order_ids": [(6, 0, [so])]})
        goi(od, "sale.advance.payment.inv", "create_invoices", [w])
        inv = self.doc("sale.order", so, "invoice_ids")["invoice_ids"][0]
        sl = sum(x["quantity"] for x in od.search_read("account.move.line", [("move_id", "=", inv), ("display_type", "=", "product")],
                                                       ["quantity"]))
        kiem(sl == 8, f"hóa đơn lập {sl:g}, cần 8")
        kiem(self.chuyen(pick)[0] == truoc[0], "giao xong mất chuyến")
        return f"tồn {ton:g} → {ton - 8:g} chỉ sau Validate; {truoc[0]}, {truoc[1]}; hóa đơn 8"

    def buoc_3(self):
        od, a, dp = self.od, self.a, self.u[DIEU_PHOI]
        self.nhap(a, "LGAP", 4, self.ngay(50), dong_y=True)
        con_som = self.ton(a, "LSOM")
        if con_som:  # phần LSOM khách trả lại ở bước 2 (điều phối bớt số lượng thì Odoo bớt lô giữ sau)
            od("stock.quant", "write", od("stock.quant", "search", [("lot_id.name", "=", "LSOM"), ("location_id.usage", "=", "internal")]),
               {"inventory_quantity": 0})
            goi(od, "stock.quant", "action_apply_inventory", od("stock.quant", "search", [
                ("lot_id.name", "=", "LSOM"), ("location_id.usage", "=", "internal")]))
        so, pick = self.don((a, 12))
        kiem({k[0]: v[0] for k, v in self.dong_phieu(pick).items()} == {"LGAP": 4, "LMUON": 8}, f"giữ {self.dong_phieu(pick)}")
        truoc, ton = self.ke_hoach(pick), self.ton(a)
        kq = self.soan(pick, chi_lo="LGAP")
        kiem(not kq.get("xong"), f"mới lấy 4/12 mà đã xong: {kq}")
        kiem(self.doc("stock.picking", pick, "pl_pick_state")["pl_pick_state"] == "picking", "đang soạn phải là picking")
        self.chan("Validate khi đang soạn dở", lambda: goi(dp, "stock.picking", "button_validate", [pick]), "in progress")
        kq = self.may.api("hoan_tat", man_hinh=self.mh)
        kiem(kq.get("hoi_soan_thieu"), f"kết thúc khi thiếu phải hỏi: {kq}")
        kq = self.may.api("hoan_tat", man_hinh=self.mh, soan_thieu=True)
        kiem(kq.get("da_soan") and kq["thieu"], f"soạn thiếu: {kq}")
        ds = self.trong_ds(pick)
        kiem(ds and ds["thieu"] and ds["soan"] == "Soạn thiếu", f"/scan phải hiện phiếu soạn thiếu: {ds}")
        m = od.search_read("stock.move", [("picking_id", "=", pick)], ["product_uom_qty", "quantity"])[0]
        kiem((m["product_uom_qty"], m["quantity"]) == (12, 4), f"phiếu trên Odoo phải hiện 4/12: {m}")
        # Hàng mới về không được tự giữ thêm vào phiếu đã soạn.
        self.nhap(a, "LMOI", 5, self.ngay(99))
        goi(od, "procurement.group", "run_scheduler")
        kiem(self.dong_phieu(pick) == {("LGAP", a["id"]): (4, 4)}, f"phiếu soạn thiếu bị giữ thêm: {self.dong_phieu(pick)}")
        kiem(self.chuyen(pick) == truoc, "soạn thiếu mất chuyến/batch")
        self.validate(dp, pick, backorder=True)
        xong = {k[0]: v[0] for k, v in self.dong_phieu(pick).items()}
        kiem(xong == {"LGAP": 4} and self.ton(a) == ton + 5 - 4, f"giao {xong}, tồn {self.ton(a):g}")
        bo = od.search_read("stock.picking", [("backorder_id", "=", pick)], ["name", "state", "pl_pick_state"])
        kiem(len(bo) == 1 and bo[0]["state"] == "assigned" and not bo[0]["pl_pick_state"], f"backorder: {bo}")
        bd = {k[0]: v[0] for k, v in self.dong_phieu(bo[0]["id"]).items()}
        kiem(bd == {"LMUON": 8}, f"backorder giữ {bd}, cần 8 lô LMUON")
        kiem(self.trong_ds(bo[0]["id"]), "backorder phải hiện trong danh sách chờ soạn")
        kiem(self.soan(bo[0]["id"]).get("da_soan"), "soạn backorder")
        self.validate(dp, bo[0]["id"])
        d = od.search_read("sale.order.line", [("order_id", "=", so)], ["qty_delivered"])[0]["qty_delivered"]
        kiem(d == 12, f"giao tổng {d:g}, cần 12")
        return f"giao 4 lô LGAP, {bo[0]['name']} giao 8 lô LMUON; phiếu thiếu hiện 4/12 ở cả hai nơi"

    def buoc_4(self):
        od, a, b, dp, tk = self.od, self.a, self.b, self.u[DIEU_PHOI], self.u[THU_KHO]
        trang_thai = lambda i: self.doc("stock.picking", i, "pl_pick_state")["pl_pick_state"]  # noqa: E731
        # Mở lại phiếu thiếu, lấy tiếp cho đủ. Khách không nhận mặt hàng B.
        so, pick = self.don((a, 3), (b, 5))
        lo_a = next(k[0] for k in self.dong_phieu(pick) if k[1] == a["id"])
        self.soan(pick, chi_lo=lo_a)
        self.may.api("hoan_tat", man_hinh=self.mh, soan_thieu=True)
        kiem(trang_thai(pick) == "short", "thiếu hẳn mặt hàng B phải là soạn thiếu")
        self.mo(pick)
        kiem(sum(v[0] for v in self.dong_phieu(pick).values()) == 8, f"mở lại phải giữ đủ 8: {self.dong_phieu(pick)}")
        kiem(self.quet(O_KE, b["barcode"], "LB").get("da_soan") and trang_thai(pick) == "picked", "lấy tiếp cho đủ")
        self.ghi_nhan(dp, pick, b, 0)
        self.validate(dp, pick, backorder=False)
        giao = {x["product_id"][0]: x["qty_delivered"] for x in od.search_read("sale.order.line", [("order_id", "=", so)],
                                                                              ["product_id", "qty_delivered"])}
        kiem(giao == {a["id"]: 3, b["id"]: 0}, f"khách không nhận B: đã giao {giao}")
        # Đơn tăng số lượng sau khi soạn.
        so, pick = self.don((b, 5))
        self.soan(pick)
        dong = od("sale.order.line", "search", [("order_id", "=", so)])
        od("sale.order.line", "write", dong, {"product_uom_qty": 7})
        kiem(trang_thai(pick) == "short" and self.trong_ds(pick), f"đơn tăng 5 → 7 sau khi soạn: {trang_thai(pick)}")
        kiem(self.dong_phieu(pick) == {("LB", b["id"]): (5, 5)}, f"số đã soạn bị đổi: {self.dong_phieu(pick)}")
        # Pick Again: về lại từ đầu.
        goi(tk, "stock.picking", "action_pl_restart_picking", [pick])
        kiem(not trang_thai(pick) and self.dong_phieu(pick) == {("LB", b["id"]): (7, 0)}, f"Pick Again: {self.dong_phieu(pick)}")
        kiem(self.soan(pick).get("da_soan"), "soạn lại từ đầu")
        # Điều phối gõ nhầm 5 rồi sửa lại 7.
        self.ghi_nhan(dp, pick, b, 5)
        self.ghi_nhan(dp, pick, b, 7)
        self.validate(dp, pick)
        d = od.search_read("sale.order.line", [("order_id", "=", so)], ["qty_delivered"])[0]["qty_delivered"]
        kiem(d == 7, f"sửa 5 rồi 7: giao {d:g}")
        return "mở lại phiếu thiếu, khách bỏ một mặt hàng, đơn tăng sau soạn, Pick Again, sửa số nhận hai lần"

    def buoc_5(self):
        od, b = self.od, self.b
        phieu = {}
        for ten in ("soan", "nut", "batch"):
            phieu[ten] = self.don((b, 2))[1]
        self.soan(phieu["soan"])
        batch = od("stock.picking.batch", "create", {"picking_ids": [(6, 0, [phieu["batch"]])]})
        goi(od, "stock.picking.batch", "action_confirm", [batch])
        for login in (MAY_QUET, THU_KHO, NV_MUA):
            u, pick = self.u[login], phieu["soan"]
            move = od("stock.move", "search", [("picking_id", "=", pick)])
            self.chan(f"{login} Validate phiếu đã soạn", lambda: goi(u, "stock.picking", "button_validate", [pick]))
            self.chan(f"{login} Validate phiếu chưa soạn", lambda: goi(u, "stock.picking", "button_validate", [phieu["nut"]]))
            ctx = {"button_validate_picking_ids": [pick], "skip_backorder": True}
            w = u("stock.backorder.confirmation", "create", {"pick_ids": [(4, pick)]}, context=ctx)
            self.chan(f"{login} hộp thoại backorder", lambda: goi(u, "stock.backorder.confirmation", "process", [w], context=ctx))
            self.chan(f"{login} Validate cả Batch", lambda: goi(u, "stock.picking.batch", "action_done", [batch]))
            self.chan(f"{login} ghi state=done lên dòng", lambda: u("stock.move", "write", move, {"state": "done"}))
            self.chan(f"{login} ghi state=done lên phiếu", lambda: u("stock.picking", "write", [pick], {"state": "done"}))
        kiem(all(self.doc("stock.picking", i, "state")["state"] == "assigned" for i in phieu.values()), "có phiếu bị đổi trạng thái")
        self.validate(self.u[DIEU_PHOI], phieu["soan"])
        self.validate(self.u[QUAN_LY], phieu["nut"])
        goi(self.u[DIEU_PHOI], "stock.picking.batch", "action_done", [batch])
        kiem(self.doc("stock.picking", phieu["batch"], "state")["state"] == "done", "điều phối Validate cả Batch")
        ml = od("stock.move.line", "search", [("picking_id", "=", phieu["soan"])])
        self.chan(f"{THU_KHO} sửa số lượng phiếu đã giao", lambda: self.u[THU_KHO]("stock.move.line", "write", ml, {"quantity": 1}))
        return "3 vai × 6 đường gọi bị từ chối; điều phối, quản lý kho được"

    def buoc_6(self):
        od, a = self.od, self.a
        q = od.search_read("stock.quant", [("product_id", "=", a["id"]), ("location_id.usage", "=", "internal"),
                                           ("quantity", ">", 3), ("lot_id.name", "=", "LMUON")], ["quantity"])
        q = q or od.search_read("stock.quant", [("product_id", "=", self.b["id"]), ("location_id.usage", "=", "internal"),
                                                ("quantity", ">", 3)], ["quantity"])
        qid, ton = q[0]["id"], q[0]["quantity"]
        kiem_ke = od.search_read("stock.location", [("usage", "=", "inventory"), ("scrap_location", "=", False)], ["id"])[0]["id"]
        o = self.doc("stock.quant", qid, "location_id", "product_id", "lot_id")
        for login in (MAY_QUET, THU_KHO):
            u = self.u[login]
            u("stock.quant", "write", [qid], {"inventory_quantity": ton - 2})
            r = self.doc("stock.quant", qid, "inventory_quantity", "inventory_quantity_set")
            kiem(r["inventory_quantity"] == ton - 2 and r["inventory_quantity_set"], f"{login} phải ghi được số đếm: {r}")
            self.chan(f"{login} Apply", lambda: goi(u, "stock.quant", "action_apply_inventory", [qid]))
            w = u("stock.inventory.adjustment.name", "create", {"quant_ids": [(6, 0, [qid])], "inventory_adjustment_name": "x"})
            # Apply và Apply All ở đầu danh sách đều mở hộp thoại này.
            self.chan(f"{login} Apply All, hộp thoại lý do", lambda: goi(u, "stock.inventory.adjustment.name", "action_apply", [w]))
            self.chan(f"{login} sửa thẳng tồn", lambda: u("stock.quant", "write", [qid], {"inventory_quantity_auto_apply": 1},
                                                          context={"inventory_mode": True}))
            loai = od.search_read("stock.picking.type", [("code", "=", "internal")], ["id"])[0]["id"]
            p = u("stock.picking", "create", {"picking_type_id": loai, "location_id": o["location_id"][0], "location_dest_id": kiem_ke,
                                              "move_ids": [(0, 0, {"name": "x", "product_id": o["product_id"][0], "product_uom_qty": 1,
                                                                   "location_id": o["location_id"][0], "location_dest_id": kiem_ke})]})
            goi(u, "stock.picking", "action_confirm", [p])
            goi(u, "stock.picking", "action_assign", [p])
            self.chan(f"{login} chuyển hàng tới địa điểm kiểm kê", lambda: goi(u, "stock.picking", "button_validate", [p]))
            goi(od, "stock.picking", "action_cancel", [p])
        r = self.doc("stock.quant", qid, "quantity", "inventory_quantity")
        kiem(r["quantity"] == ton and r["inventory_quantity"] == ton - 2, f"bị từ chối mà tồn đổi: {r}")
        goi(self.u[QUAN_LY], "stock.quant", "action_apply_inventory", [qid])
        kiem(self.doc("stock.quant", qid, "quantity")["quantity"] == ton - 2, "quản lý kho Apply không đổi tồn")
        return f"2 vai ghi số đếm được, 4 đường Apply bị từ chối; quản lý kho Apply: {ton:g} → {ton - 2:g}"

    def so_lan_soan(self, pick):
        return self.od("mail.message", "search_count", [("model", "=", "stock.picking"), ("res_id", "=", pick),
                                                        ("body", "ilike", "waiting for delivery")])

    def buoc_7(self):
        a, b = self.a, self.b
        self.nhap(a, "LMAY", 40, self.ngay(97))
        self.nhap(b, "LMAYB", 40, self.ngay(97))
        may2 = MayQuet(self.url, self.db)
        may2.dang_nhap(self.mk_may)

        def ma_cua(pick, sp):
            return [(O_KE, sp["barcode"], k[0]) for k in self.dong_phieu(pick) if k[1] == sp["id"]]

        def quet2(mh, *ma):
            for m in ma:
                kq = may2.api("quet", man_hinh=mh, ma=m)
                mh = kq.get("man_hinh", mh)
                if kq.get("xong"):
                    break
            return kq

        # Máy 1 soạn xong, máy 2 còn giữ màn hình cũ: quét đúng mã, mã bậy, nhập số, kết thúc đều phải bị báo.
        pick = self.don((a, 2))[1]
        mh2 = may2.api("mo_phieu", picking_id=pick)["man_hinh"]
        kiem(self.soan(pick).get("da_soan"), "máy 1 soạn")
        for viec, kq in (("quét ô kệ", may2.api("quet", man_hinh=mh2, ma=O_KE)),
                         ("quét mã bậy", may2.api("quet", man_hinh=mh2, ma="MA-BAY-123")),
                         ("nhập số", may2.api("so_luong", man_hinh=mh2, so_luong=2)),
                         ("kết thúc", may2.api("hoan_tat", man_hinh=mh2, soan_thieu=True))):
            kiem("máy khác" in kq.get("loi", "") and not kq.get("xong"), f"máy 2 {viec}: {kq}")
        kiem(self.so_lan_soan(pick) == 1, f"ghi đã soạn {self.so_lan_soan(pick)} lần")
        print(f"  máy 2: {kq['loi']}")
        # Phiếu hai mặt hàng: mỗi máy lấy một mặt hàng.
        pick = self.don((a, 2), (b, 2))[1]
        self.mo(pick)
        mh2 = may2.api("mo_phieu", picking_id=pick)["man_hinh"]
        for ma in ma_cua(pick, a):
            self.quet(*ma)
        kiem("soạn dở" in may2.api("mo_phieu", picking_id=pick)["thong_bao"]["noi_dung"], "mở phiếu máy khác đang soạn phải nhắc")
        lai = quet2(mh2, *ma_cua(pick, a)[0])
        kiem(not lai.get("xong"), f"máy 2 quét lại hàng máy 1 đã lấy: {lai}")
        print(f"  máy 2 quét lại hàng đã lấy: {lai.get('loi') or lai['thong_bao']['noi_dung']}")
        mh2 = may2.api("mo_phieu", picking_id=pick)["man_hinh"]
        for ma in ma_cua(pick, b):
            kq = quet2(mh2, *ma)
        kiem(kq.get("da_soan") and not kq["thieu"], f"máy 2 lấy phần còn lại: {kq}")
        kiem(all(v[0] == v[1] for v in self.dong_phieu(pick).values()), f"{self.dong_phieu(pick)}")
        # Hai máy quét mã cuối cùng một lúc, lặp lại vài phiếu.
        for _ in range(4):
            pick = self.don((b, 2))[1]
            self.mo(pick)
            mh2 = may2.api("mo_phieu", picking_id=pick)["man_hinh"]
            ma = ma_cua(pick, b)[0]
            self.quet(*ma[:-1])
            quet2(mh2, *ma[:-1])
            with ThreadPoolExecutor(2) as ex:
                kq = list(ex.map(lambda x: x[0].api("quet", man_hinh=x[1], ma=ma[-1]), ((self.may, self.mh), (may2, mh2))))
            kiem(sum(bool(k.get("xong")) for k in kq) == 1 and sum("máy khác" in k.get("loi", "") for k in kq) == 1,
                 f"quét cùng lúc: {kq}")
            kiem(self.so_lan_soan(pick) == 1 and sum(v[1] for v in self.dong_phieu(pick).values()) == 2,
                 f"{self.so_lan_soan(pick)} lần, {self.dong_phieu(pick)}")
        return "màn hình cũ bị báo ở 4 thao tác; mỗi máy một mặt hàng được; 4 lần quét cùng lúc, mỗi phiếu ghi một lần"

    def that_bai(self, u, *pick, ngay=1):
        w = u("pl.delivery.failed", "create", {"reason": "absent", "new_date": self.ngay(ngay), "note": "Gọi không nghe"},
              context={"active_ids": list(pick), "active_model": "stock.picking"})
        return u("pl.delivery.failed", "action_apply", [w])

    def buoc_8(self):
        a, dp = self.a, self.u[DIEU_PHOI]
        so, pick = self.don((a, 3))
        self.chan("báo giao thất bại khi chưa có chuyến", lambda: self.that_bai(dp, pick), "not out for delivery")
        truoc = self.ke_hoach(pick)
        kiem(all(truoc), f"phải có chuyến, batch: {truoc}")
        self.soan(pick)
        giu, ton = self.dong_phieu(pick), self.ton(a)
        for login in (THU_KHO, MAY_QUET):
            self.chan(f"{login} báo giao thất bại", lambda: self.that_bai(self.u[login], pick))
        self.chan("ngày giao lại đã qua", lambda: self.that_bai(dp, pick, ngay=-1), "past")
        kiem(self.chuyen(pick) == truoc, "bị từ chối mà phiếu đã rời chuyến")
        gio = self.doc("stock.picking", pick, "scheduled_date")["scheduled_date"][11:]
        self.that_bai(dp, pick)
        p = self.doc("stock.picking", pick, "state", "pl_trip_id", "batch_id", "pl_pick_state", "scheduled_date", "pl_failed_reason")
        kiem(p["state"] == "assigned" and not p["pl_trip_id"] and not p["batch_id"] and p["pl_pick_state"] == "picked", f"{p}")
        ngay = dt.datetime.fromisoformat(p["scheduled_date"]) + dt.timedelta(hours=7)
        kiem(ngay.date().isoformat() == self.ngay(1) and p["scheduled_date"][11:] == gio, f"ngày giao mới {p['scheduled_date']}")
        kiem(self.dong_phieu(pick) == giu and self.ton(a) == ton, "giao thất bại mà số giữ hoặc tồn đổi")
        self.chan("báo thất bại lần hai", lambda: self.that_bai(dp, pick), "not out for delivery")
        lai = self.ke_hoach(pick)
        kiem(all(lai) and lai != truoc, f"kế hoạch mới phải lấy lại phiếu: {lai}, trước {truoc}")
        self.validate(dp, pick)
        d = self.od.search_read("sale.order.line", [("order_id", "=", so)], ["qty_delivered"])[0]["qty_delivered"]
        kiem(d == 3 and self.ton(a) == ton - 3, f"giao lại: đã giao {d:g}, tồn {self.ton(a):g}")
        return f"{truoc[0]} → {lai[0]}, giữ nguyên hàng đã soạn; giao lại đủ 3"

    def buoc_9(self):
        od, a, nv, tk = self.od, self.a, self.u[NV_MUA], self.u[THU_KHO]
        mua = lambda sl: nv("purchase.order", "create", {"partner_id": self.ncc, "order_line": [  # noqa: E731
            (0, 0, {"product_id": a["id"], "product_qty": sl, "price_unit": 500})]})
        ban = lambda sl: od("sale.order", "create", {"partner_id": self.khach, "order_line": [  # noqa: E731
            (0, 0, {"product_id": a["id"], "product_uom_qty": sl, "price_unit": 1000})]})
        self.chan("đơn mua -5", lambda: mua(-5), "negative")
        self.chan("đơn bán -5", lambda: ban(-5), "negative")
        po, so = mua(0), ban(0)
        self.chan("xác nhận đơn mua 0", lambda: goi(nv, "purchase.order", "button_confirm", [po]), "greater than 0")
        self.chan("xác nhận đơn bán 0", lambda: goi(od, "sale.order", "action_confirm", [so]), "greater than 0")
        self.chan("sửa đơn mua thành -1", lambda: nv("purchase.order.line", "write", self.doc("purchase.order", po, "order_line")["order_line"],
                                                    {"product_qty": -1}), "negative")

        def ghi(pick, lo, sl):
            ml = od.search_read("stock.move.line", [("picking_id", "=", pick)], ["id"])[0]["id"]
            # Không ghi picked: trên form, Odoo chỉ đánh dấu lúc Validate, bị chặn thì hoàn lại nên sửa số lại được.
            tk("stock.move.line", "write", [ml], {"lot_name": lo, "quantity": sl, "expiration_date": self.ngay(95) + " 05:00:00"})
            return ml

        ton = self.ton(a)
        pick = self.phieu_nhap(a, 10)
        ghi(pick, "LDU", 15)
        self.chan("nhận 15/10", lambda: goi(tk, "stock.picking", "button_validate", [pick]), "More goods received than ordered")
        kiem(self.ton(a) == ton and self.doc("stock.picking", pick, "state")["state"] == "assigned", "bị chặn mà tồn đổi")
        ghi(pick, "LDU", 6)
        self.validate(tk, pick, backorder=True)
        bo = od.search_read("stock.picking", [("backorder_id", "=", pick)], ["id"])[0]["id"]
        ghi(bo, "LDU2", 5)
        self.chan("nhận tiếp 5 khi chỉ còn 4", lambda: goi(tk, "stock.picking", "button_validate", [bo]), "ordered 10, received 11")
        ml = ghi(bo, "LDU2", 4)
        self.validate(tk, bo)
        kiem(self.ton(a) == ton + 10, f"tồn {self.ton(a):g}, cần {ton + 10:g}")
        self.chan("sửa phiếu nhập đã xong lên 9", lambda: self.u[QUAN_LY]("stock.move.line", "write", [ml], {"quantity": 9}), "More goods received")
        # Trả nhà cung cấp 4 rồi nhận bù 4: tổng vẫn bằng số đặt, phải cho qua.
        for goc in (bo, None):
            goc = goc or tra
            w = tk("stock.return.picking", "create", {"picking_id": goc}, context={"active_id": goc, "active_model": "stock.picking"})
            d = tk.search_read("stock.return.picking.line", [("wizard_id", "=", w)], ["id"])[0]["id"]
            tk("stock.return.picking.line", "write", [d], {"quantity": 4})
            goi(tk, "stock.return.picking", "action_create_returns", [w])
            tra = od.search_read("stock.picking", [("return_id", "=", goc)], ["id"])[0]["id"]
            self.validate(tk, tra)
        kiem(self.ton(a) == ton + 10, f"trả 4, nhận bù 4: tồn {self.ton(a):g}")
        return "âm và 0 bị chặn ở mua, bán; 15/10 và 6+5/10 bị chặn; 6+4, trả rồi nhận bù 4 qua được"

    def chay(self, bang):
        for i in range(len(Bang.BUOC)):
            bang.chay(i, getattr(self, f"buoc_{i}"))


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
        Kho(ket_noi(url, args.db), url, args.db).chay(bang)
    finally:
        bang.in_ra()
        if args.keep:
            print(f"\nGiữ database {args.db}")
        else:
            ql.xoa(args.db)
            print(f"\nĐã xóa {args.db}")
    print("PASS: soạn không trừ tồn, giao đúng số và lô, HSD đúng bao bì, đúng quyền Validate và Apply")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        sys.exit(f"FAIL: {e}")
    except xmlrpc.client.Fault as e:
        sys.exit(f"Lỗi từ Odoo: {check_o2c.loi_odoo(e)}")
    except (ConnectionError, OSError) as e:
        sys.exit(f"Không kết nối được Odoo: {e}. Kiểm tra docker compose ps và --url")
