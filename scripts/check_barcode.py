#!/usr/bin/env python3
"""Chạy thử quét mã vạch (OCA stock_barcodes) trên bản nhân bản của database chính, xong thì xóa bản đó.

Nhân bản pl_moc thành pl_barcode_check rồi làm lần lượt. Mọi lần quét đi qua đúng hàm mà màn hình quét gọi
(ghi mã vào ô barcode rồi gọi dummy_on_barcode_scanned), giống test của module OCA:

0. Cấu hình: chạy scripts/setup_barcode.py lên bản nhân bản, chạy lần hai phải không đổi gì. Kiểm tra mã vạch có
   sẵn: sản phẩm, ô kệ, loại thao tác đều có mã.
1. Nhập kho: đơn mua 1 thùng một mã của Wilmar, mở màn hình quét của phiếu nhập. Quét sản phẩm trước ô kệ phải
   bị từ chối. Quét ô kệ của sản phẩm → sản phẩm → số lô mới → nhập số lượng → Confirm → Validate.
   Kiểm tra: phiếu done, lô mới nằm ở ô vừa quét, có hạn dùng.
2. Xuất kho FEFO: đơn bán 1 thùng cùng mã cho khách có hạn dùng tối thiểu thấp nhất, Odoo giữ lô hạn gần nhất.
   Mở màn hình quét của phiếu xuất. Quét sản phẩm trước ô kệ phải bị từ chối. Quét ô → sản phẩm → lô khác cùng
   ô (hạn xa hơn) phải báo Wrong lot, không ghi gì. Quét lô không tồn tại phải bị từ chối. Quét đúng lô đang
   giữ → dòng picked đủ số lượng → Validate. Kiểm tra: phiếu done, tồn lô giữ giảm 1 thùng, lô sai không đổi.
3. Kiểm kê: mở màn hình Inventory của app Barcodes. Quét sản phẩm trước ô kệ phải bị từ chối. Quét ô → sản
   phẩm → lô → nhập số đếm thiếu 2 so với tồn → Confirm; đếm lại thì thay số cũ → Apply.
   Kiểm tra: tồn của lô bằng số đếm.

In bảng PASS/FAIL từng bước. Sai điều nào thì in FAIL, mã thoát khác 0.

    python scripts/check_barcode.py
    python scripts/check_barcode.py --keep         # giữ database check để xem trên giao diện
    python scripts/check_barcode.py --skip-setup   # thử âm: giữ tùy chọn mặc định của module, phải FAIL ở bước 1

Mật khẩu như scripts/seminar3: admin lấy từ ODOO_PASSWORD, master từ ODOO_MASTER_PASSWORD hoặc
config/odoo.conf.
"""

import argparse
import getpass
import os
import subprocess
import sys
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

import check_o2c  # noqa: E402
from chung import DB_CHINH, URL, QuanLyDb, ket_noi, kiem  # noqa: E402

DB_CHECK = "pl_barcode_check"
NCC = "NCC01"  # Wilmar
LO_MOI = "LBARCODE01"
LO_KHONG_CO = "LKHONGCO99"
THIEU_KIEM_KE = 2
W_PHIEU = "wiz.stock.barcodes.read.picking"
W_KIEM_KE = "wiz.stock.barcodes.read.inventory"
TRUONG = ["step", "message_type", "message", "location_id", "product_id", "lot_id", "lot_name", "product_qty"]


class Bang(check_o2c.Bang):
    BUOC = ["Cấu hình quét, mã có sẵn", "Nhập: ô → sản phẩm → lô mới", "Xuất FEFO: quét nhầm lô bị từ chối",
            "Kiểm kê: ô → sản phẩm → lô → số đếm"]


def goi(od, model, method, *args, **kw):
    """Như chung.goi. Thêm lỗi "dictionary key must be string": action_confirm của stock_barcodes 18.0 trả về
    dict có khóa số (đã sửa ở PR OCA/stock-logistics-barcode#787), XML-RPC chỉ báo lỗi khi đóng gói kết quả, lúc
    giao dịch đã commit xong."""
    try:
        return od(model, method, *args, **kw)
    except xmlrpc.client.Fault as e:
        if "cannot marshal" in e.faultString or "dictionary key must be string" in e.faultString:
            return None
        raise


def ten(gia_tri):
    return gia_tri[1] if gia_tri else "-"


class Barcode:
    def __init__(self, od, url, db, bo_cau_hinh=False):
        self.od, self.url, self.db, self.bo_cau_hinh = od, url, db, bo_cau_hinh

    # ------------------------------------------------------------------ quét

    def quet(self, model, wid, ma, truong=TRUONG):
        """Một lần quét như máy quét gửi mã vào màn hình. Trả về trạng thái màn hình sau khi quét."""
        self.od(model, "write", [wid], {"barcode": ma})
        goi(self.od, model, "dummy_on_barcode_scanned", [wid])
        r = self.od(model, "read", [wid], fields=truong)[0]
        print(f"  quét {ma:<15} → {r['message_type']}: {r['message']}")
        return r

    def quet_bi_tu_choi(self, model, wid, ma, loai=("not_found", "more_match")):
        r = self.quet(model, wid, ma)
        kiem(r["message_type"] in loai, f"quét {ma} phải bị từ chối, màn hình báo {r['message_type']}: {r['message']}")
        return r

    def quet_duoc(self, model, wid, ma):
        r = self.quet(model, wid, ma)
        kiem(r["message_type"] not in ("not_found", "more_match"), f"quét {ma} bị từ chối: {r['message']}")
        return r

    def man_hinh_phieu(self, pick_id):
        """Nút Scan barcodes trên phiếu: tạo màn hình quét theo nhóm tùy chọn của loại thao tác."""
        goi(self.od, "stock.picking", "action_barcode_scan", [pick_id])
        wid = self.od(W_PHIEU, "search", [("picking_id", "=", pick_id)], order="id desc", limit=1)
        kiem(wid, f"không mở được màn hình quét của phiếu {pick_id}")
        return wid[0]

    # ------------------------------------------------------------------ bước 0

    def buoc_0(self):
        od = self.od
        lenh = [sys.executable, str(ROOT / "scripts" / "setup_barcode.py"), "--url", self.url, "--db", self.db]
        for lan in () if self.bo_cau_hinh else (1, 2):
            kq = subprocess.run(lenh, capture_output=True, text=True, encoding="utf-8", env=dict(os.environ))
            kiem(kq.returncode == 0, f"setup_barcode.py lỗi:\n{kq.stdout[-800:]}\n{kq.stderr[-800:]}")
            cuoi = next(d for d in reversed(kq.stdout.strip().splitlines()) if d.startswith("Gán nhóm"))
            print(f"  setup_barcode.py lần {lan}: {cuoi}")
        if self.bo_cau_hinh:
            print("  --skip-setup: không chạy setup_barcode.py, giữ tùy chọn mặc định của stock_barcodes")
        else:
            kiem(cuoi == "Gán nhóm: 0; tùy chọn tạo mới: 0, sửa: 0", f"chạy lại setup_barcode.py vẫn sửa: {cuoi}")

        dem = {}
        for model, dk in [("product.product", [("default_code", "=like", "NCC%")]),
                          ("stock.location", [("usage", "=", "internal")]),
                          ("stock.picking.type", [("active", "=", True)])]:
            tong = od(model, "search_count", dk)
            co = od(model, "search_count", dk + [("barcode", "!=", False)])
            dem[model] = f"{co}/{tong}"
            kiem(tong and co == tong, f"{model}: {tong - co}/{tong} bản ghi chưa có mã vạch")
        print(f"  Có mã vạch: {dem}")

        sp = od.search_read("product.product", [("default_code", "=like", f"{NCC}-%"), ("barcode", "!=", False)],
                            ["default_code", "display_name", "barcode", "expiration_time"], order="default_code")
        for p in sp:
            thung = od.search_read("product.packaging", [("product_id", "=", p["id"]), ("qty", ">", 1)], ["qty"])
            o_ke = self.o_ke_cua(p["id"])
            if thung and len(o_ke) == 1 and len(self.lo_trong_o(p["id"], o_ke[0]["id"])) >= 2:
                self.sp = dict(p, n=thung[0]["qty"], o=o_ke[0])
                break
        else:
            raise AssertionError(f"không có mã {NCC} nào có thùng và nằm ở một ô với ít nhất 2 lô")
        print(f"  Sản phẩm thử: {self.sp['display_name']} (mã {self.sp['barcode']}), thùng {self.sp['n']:g}, "
              f"ô {self.sp['o']['complete_name']} (mã {self.sp['o']['barcode']})")
        cau_hinh = "bỏ qua setup_barcode.py" if self.bo_cau_hinh else "setup_barcode.py chạy lại 0 thay đổi"
        return f"{cau_hinh}; có mã {dem}"

    def o_ke_cua(self, sp_id):
        quant = self.od.search_read("stock.quant", [("product_id", "=", sp_id), ("location_id.usage", "=", "internal"),
                                                    ("quantity", ">", 0)], ["location_id"])
        ids = sorted({q["location_id"][0] for q in quant})
        return self.od("stock.location", "read", ids, fields=["complete_name", "barcode"])

    def lo_trong_o(self, sp_id, o_id):
        """Các lô còn tồn của sản phẩm ở ô, hạn gần nhất trước: [{lot_id, name, han, sl}]."""
        quant = self.od.search_read("stock.quant", [("product_id", "=", sp_id), ("location_id", "=", o_id),
                                                    ("quantity", ">", 0)], ["lot_id", "quantity"])
        lot = {l["id"]: l for l in self.od("stock.lot", "read", [q["lot_id"][0] for q in quant],
                                            fields=["name", "expiration_date"])}
        return sorted((dict(lot_id=q["lot_id"][0], name=lot[q["lot_id"][0]]["name"],
                            han=lot[q["lot_id"][0]]["expiration_date"], sl=q["quantity"]) for q in quant),
                      key=lambda x: x["han"])

    def ton_lo(self, lot_id, o_id):
        return sum(q["quantity"] for q in self.od.search_read(
            "stock.quant", [("lot_id", "=", lot_id), ("location_id", "=", o_id)], ["quantity"]))

    # ------------------------------------------------------------------ bước 1

    def buoc_1(self):
        od, sp = self.od, self.sp
        sl = sp["n"]
        ncc = od.search_read("res.partner", [("ref", "=", NCC), ("parent_id", "=", False)], ["name"])
        kiem(ncc, f"không có nhà cung cấp {NCC}")
        po = od("purchase.order", "create", {"partner_id": ncc[0]["id"],
                                             "order_line": [(0, 0, {"product_id": sp["id"], "product_qty": sl})]})
        goi(od, "purchase.order", "button_confirm", [po])
        don = od("purchase.order", "read", [po], fields=["name", "picking_ids"])[0]
        kiem(len(don["picking_ids"]) == 1, f"{don['name']} có {len(don['picking_ids'])} phiếu nhập")
        pick = don["picking_ids"][0]
        phieu = od("stock.picking", "read", [pick], fields=["name"])[0]["name"]
        wid = self.man_hinh_phieu(pick)
        r = od(W_PHIEU, "read", [wid], fields=["message", "location_dest_id"])[0]
        print(f"  {don['name']}, {phieu}: màn hình quét mở, {r['message']}, ô đích {ten(r['location_dest_id'])}")
        kiem(not r["location_dest_id"], f"ô đích phải trống để bắt quét, đang {ten(r['location_dest_id'])}")

        self.quet_bi_tu_choi(W_PHIEU, wid, sp["barcode"])
        r = self.quet_duoc(W_PHIEU, wid, sp["o"]["barcode"])
        r = self.quet_duoc(W_PHIEU, wid, sp["barcode"])
        kiem(r["product_id"] and r["product_id"][0] == sp["id"], f"màn hình nhận sản phẩm {ten(r['product_id'])}")
        r = self.quet_duoc(W_PHIEU, wid, LO_MOI)
        kiem(r["lot_name"] == LO_MOI, f"màn hình nhận số lô {r['lot_name']}, cần {LO_MOI}")
        od(W_PHIEU, "write", [wid], {"product_qty": sl})
        goi(od, W_PHIEU, "action_confirm", [wid])
        dong = od.search_read("stock.move.line", [("picking_id", "=", pick)],
                              ["location_dest_id", "lot_name", "qty_picked", "picked"])
        print(f"  Confirm: {[(ten(d['location_dest_id']), d['lot_name'], d['qty_picked']) for d in dong]}")
        kiem(len(dong) == 1 and dong[0]["location_dest_id"][0] == sp["o"]["id"] and dong[0]["lot_name"] == LO_MOI
             and dong[0]["qty_picked"] == sl and dong[0]["picked"],
             f"dòng phiếu nhập sau Confirm: {dong}")
        goi(od, W_PHIEU, "action_validate_picking", [wid])
        tt = od("stock.picking", "read", [pick], fields=["state"])[0]["state"]
        kiem(tt == "done", f"{phieu} đang {tt} sau Validate")
        lo = od.search_read("stock.lot", [("name", "=", LO_MOI), ("product_id", "=", sp["id"])], ["expiration_date"])
        kiem(lo and lo[0]["expiration_date"], f"lô {LO_MOI}: {lo}, cần có hạn dùng")
        ton = self.ton_lo(lo[0]["id"], sp["o"]["id"])
        kiem(ton == sl, f"lô {LO_MOI} ở {sp['o']['complete_name']}: tồn {ton}, cần {sl:g}")
        print(f"  {phieu} done: lô {LO_MOI} {ton:g} ở {sp['o']['complete_name']}, hạn {lo[0]['expiration_date']}")
        return f"{don['name']}, {phieu}: {sp['o']['barcode']} → {sp['barcode']} → {LO_MOI} → {sl:g}; done"

    # ------------------------------------------------------------------ bước 2

    def buoc_2(self):
        od, sp = self.od, self.sp
        sl = sp["n"]
        kh = od.search_read("res.partner", [("customer_rank", ">", 0), ("parent_id", "=", False),
                                            ("pl_min_shelf_life_pct", ">", 0)],
                            ["name", "pl_min_shelf_life_pct"], order="pl_min_shelf_life_pct asc, id")
        kiem(kh, "không có khách nào có hạn dùng tối thiểu")
        so = od("sale.order", "create", {"partner_id": kh[0]["id"],
                                         "order_line": [(0, 0, {"product_id": sp["id"], "product_uom_qty": sl})]})
        goi(od, "sale.order", "action_confirm", [so])
        don = od("sale.order", "read", [so], fields=["name", "picking_ids"])[0]
        kiem(len(don["picking_ids"]) == 1, f"{don['name']} có {len(don['picking_ids'])} phiếu xuất")
        pick = don["picking_ids"][0]
        phieu = od("stock.picking", "read", [pick], fields=["name", "state"])[0]
        giu = od.search_read("stock.move.line", [("picking_id", "=", pick)], ["location_id", "lot_id", "quantity"])
        kiem(phieu["state"] == "assigned" and len(giu) == 1 and giu[0]["quantity"] == sl,
             f"{phieu['name']} {phieu['state']}, giữ {giu}")
        lo_o = self.lo_trong_o(sp["id"], giu[0]["location_id"][0])
        lo_giu = next(l for l in lo_o if l["lot_id"] == giu[0]["lot_id"][0])
        kiem(lo_giu == lo_o[0], f"FEFO: giữ lô {lo_giu['name']} hạn {lo_giu['han']}, ô có lô hạn gần hơn {lo_o[0]}")
        lo_sai = lo_o[1]
        print(f"  {don['name']} cho {kh[0]['name']} ({kh[0]['pl_min_shelf_life_pct']}%), {phieu['name']}: giữ lô "
              f"{lo_giu['name']} hạn {lo_giu['han']} ở {ten(giu[0]['location_id'])}; lô sai để thử "
              f"{lo_sai['name']} hạn {lo_sai['han']}")
        ton_giu, ton_sai = self.ton_lo(lo_giu["lot_id"], sp["o"]["id"]), self.ton_lo(lo_sai["lot_id"], sp["o"]["id"])

        wid = self.man_hinh_phieu(pick)
        self.quet_bi_tu_choi(W_PHIEU, wid, sp["barcode"])
        self.quet_duoc(W_PHIEU, wid, sp["o"]["barcode"])
        self.quet_duoc(W_PHIEU, wid, sp["barcode"])
        r = self.quet_bi_tu_choi(W_PHIEU, wid, lo_sai["name"])
        kiem("Wrong lot" in (r["message"] or ""), f"quét lô {lo_sai['name']} phải báo Wrong lot: {r['message']}")
        self.quet_bi_tu_choi(W_PHIEU, wid, LO_KHONG_CO)
        picked = od.search_read("stock.move.line", [("picking_id", "=", pick), ("qty_picked", ">", 0)], ["lot_id"])
        kiem(not picked, f"sau khi quét nhầm lô, phiếu đã ghi {picked}")
        self.quet_duoc(W_PHIEU, wid, lo_giu["name"])
        dong = od.search_read("stock.move.line", [("picking_id", "=", pick)], ["lot_id", "qty_picked", "picked"])
        kiem(len(dong) == 1 and dong[0]["lot_id"][0] == lo_giu["lot_id"] and dong[0]["qty_picked"] == sl
             and dong[0]["picked"], f"dòng phiếu xuất sau khi quét đúng lô: {dong}")
        goi(od, W_PHIEU, "action_validate_picking", [wid])
        tt = od("stock.picking", "read", [pick], fields=["state"])[0]["state"]
        kiem(tt == "done", f"{phieu['name']} đang {tt} sau Validate")
        sau_giu, sau_sai = self.ton_lo(lo_giu["lot_id"], sp["o"]["id"]), self.ton_lo(lo_sai["lot_id"], sp["o"]["id"])
        kiem(ton_giu - sau_giu == sl and sau_sai == ton_sai,
             f"tồn lô {lo_giu['name']} {ton_giu:g} → {sau_giu:g}, lô {lo_sai['name']} {ton_sai:g} → {sau_sai:g}")
        print(f"  {phieu['name']} done: lô {lo_giu['name']} {ton_giu:g} → {sau_giu:g}, lô {lo_sai['name']} giữ "
              f"{sau_sai:g}")
        return (f"{don['name']}, {phieu['name']}: giữ {lo_giu['name']}; quét {lo_sai['name']} báo Wrong lot, "
                f"{LO_KHONG_CO} bị từ chối; quét {lo_giu['name']} → done")

    # ------------------------------------------------------------------ bước 3

    def buoc_3(self):
        od, sp = self.od, self.sp
        lo = self.lo_trong_o(sp["id"], sp["o"]["id"])[-1]
        ton = self.ton_lo(lo["lot_id"], sp["o"]["id"])
        dem = ton - THIEU_KIEM_KE
        hd = od.search_read("ir.model.data", [("module", "=", "stock_barcodes"),
                                              ("name", "=", "stock_barcodes_action_inventory")], ["res_id"])
        kiem(hd, "không có nút Inventory của app Barcodes")
        goi(od, "stock.barcodes.action", "open_action", [hd[0]["res_id"]])
        wid = od(W_KIEM_KE, "search", [], order="id desc", limit=1)
        kiem(wid, "không mở được màn hình kiểm kê")
        wid = wid[0]
        self.quet_bi_tu_choi(W_KIEM_KE, wid, sp["barcode"])
        r = self.quet_duoc(W_KIEM_KE, wid, sp["o"]["barcode"])
        kiem(r["location_id"] and r["location_id"][0] == sp["o"]["id"], f"màn hình nhận ô {ten(r['location_id'])}")
        self.quet_duoc(W_KIEM_KE, wid, sp["barcode"])
        r = self.quet_duoc(W_KIEM_KE, wid, lo["name"])
        kiem(r["lot_id"] and r["lot_id"][0] == lo["lot_id"], f"màn hình nhận lô {ten(r['lot_id'])}")
        # Đếm lần đầu sai thêm 1 rồi đếm lại: số mới phải thay số cũ.
        for so_dem in (dem - 1, dem):
            if so_dem != dem - 1:
                self.quet_duoc(W_KIEM_KE, wid, sp["barcode"])
                self.quet_duoc(W_KIEM_KE, wid, lo["name"])
            od(W_KIEM_KE, "write", [wid], {"product_qty": so_dem})
            goi(od, W_KIEM_KE, "action_confirm", [wid])
            q = od.search_read("stock.quant", [("lot_id", "=", lo["lot_id"]), ("location_id", "=", sp["o"]["id"])],
                               ["inventory_quantity", "inventory_quantity_set"])
            print(f"  Confirm số đếm {so_dem:g}: quant ghi {q[0]['inventory_quantity']:g}")
            kiem(q[0]["inventory_quantity_set"] and q[0]["inventory_quantity"] == so_dem,
                 f"số đếm của lô {lo['name']}: {q}, cần {so_dem:g}")
        o = od(W_KIEM_KE, "read", [wid], fields=["location_id", "count_inventory_quants"])[0]
        kiem(o["location_id"] and o["location_id"][0] == sp["o"]["id"], f"ô sau Confirm: {ten(o['location_id'])}")
        kiem(o["count_inventory_quants"] == 1, f"màn hình có {o['count_inventory_quants']} quant đã đếm, cần 1")

        ad = goi(od, W_KIEM_KE, "apply_inventory", [wid])
        kiem(isinstance(ad, dict) and ad.get("res_model") == "stock.inventory.adjustment.name",
             f"Apply mở {ad}")
        ctx = ad["context"]
        wa = od(ad["res_model"], "create", {}, context=ctx)
        goi(od, ad["res_model"], "action_apply", [wa], context=ctx)
        sau = self.ton_lo(lo["lot_id"], sp["o"]["id"])
        kiem(sau == dem, f"tồn lô {lo['name']} sau Apply {sau:g}, cần {dem:g}")
        print(f"  Apply: lô {lo['name']} ở {sp['o']['complete_name']} {ton:g} → {sau:g}")
        return f"{sp['o']['barcode']} → {sp['barcode']} → {lo['name']}: đếm {dem:g}, tồn {ton:g} → {sau:g}"

    def chay(self, bang):
        for so_buoc in range(len(bang.BUOC)):
            bang.chay(so_buoc, getattr(self, f"buoc_{so_buoc}"))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--src", default=DB_CHINH)
    p.add_argument("--db", default=DB_CHECK)
    p.add_argument("--keep", action="store_true", help="không xóa database check")
    p.add_argument("--skip-setup", action="store_true",
                   help="thử âm: không chạy setup_barcode.py trên bản nhân bản, phải FAIL ở bước 1")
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
        Barcode(ket_noi(url, args.db), url, args.db, args.skip_setup).chay(bang)
    finally:
        bang.in_ra()
        if args.keep:
            print(f"\nGiữ database {args.db}")
        else:
            ql.xoa(args.db)
            print(f"\nĐã xóa {args.db}")
    print("PASS: nhập quét ô, lô mới; xuất FEFO từ chối quét nhầm lô; kiểm kê quét ô, lô đều đúng")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        sys.exit(f"FAIL: {e}")
    except xmlrpc.client.Fault as e:
        sys.exit(f"Lỗi từ Odoo: {check_o2c.loi_odoo(e)}")
    except (ConnectionError, OSError) as e:
        sys.exit(f"Không kết nối được Odoo: {e}. Kiểm tra docker compose ps và --url")
