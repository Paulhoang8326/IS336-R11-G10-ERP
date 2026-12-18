#!/usr/bin/env python3
"""Tạo lịch sử bán hàng vài tuần trước cho báo cáo (docs/bao_cao.md), chỉ trên pl_demo nhân bản từ pl_moc.

Database chính mới dựng chỉ có báo giá của ngày mốc: báo cáo doanh số, tuổi nợ, xuất kho đều trống. Script tạo
khoảng 4-6 tuần đơn bán đã giao và đã xuất hóa đơn, lùi ngày về quá khứ:

1. Mỗi tuần 2 ngày giao (thứ Ba, thứ Sáu), mỗi ngày 3-4 đơn, mỗi đơn một khách khác nhau, 2-3 dòng, 1-3 thùng
   mỗi dòng. Đơn có số tham chiếu khách LS<yyyymmdd>-<nn>.
2. Xác nhận đơn (admin), giữ hàng FEFO theo hạn dùng tối thiểu của khách tại ngày giao, giao đúng số đã giữ
   (không đủ thì bỏ phần thiếu, không tạo backorder), lùi ngày đơn, ngày giao, ngày bút toán kho về ngày giao.
3. Lập hóa đơn theo số đã giao, ngày hóa đơn = ngày giao, ngày đến hạn theo điều khoản thanh toán của khách.
4. Thu tiền một phần số hóa đơn, ngày thu lùi về quá khứ, để có đủ ba nhóm: đã trả, chưa đến hạn, quá hạn.

Chỉ lấy hàng đang rảnh (tồn trừ phần đã giữ cho đơn khác), nên không làm âm tồn và không lấy hàng của đơn đang chờ
giao. Không đụng khách, sản phẩm của kịch bản demo (tham số pl_demo.kich_ban do make_demo_db.py ghi), khách demo
của portal (portal/backend/.env.example) và 15 mã có quy tắc tồn Min/Max (để màn hình Replenishment không đổi).
Khách có hạn mức dưới 15 triệu bị bỏ qua, để đơn lịch sử không vướng giữ đơn công nợ.

Tái lập được: cùng database nguồn, cùng --den-ngay, --so-tuan, --seed thì ra cùng đơn, cùng khách, cùng số
lượng, cùng nhóm trả tiền. Chạy lại khi đã có đơn LS... thì không tạo thêm, chỉ in tóm tắt.

Chỉ chạy trên database tên pl_demo (hoặc pl_demo_<gì đó>, trừ pl_demo_clean) đã được nhân bản từ pl_moc: có tham
số pl_demo.kich_ban (make_demo_db.py) hoặc pl_seed_history.nguon (--tao-lai). Từ chối pl_moc và database khác.

    python scripts/seed_history.py                       # ghi vào pl_demo có sẵn
    python scripts/seed_history.py --tao-lai              # xóa pl_demo, nhân bản lại từ pl_moc rồi ghi
    python scripts/seed_history.py --db pl_demo_ls --tao-lai --src pl_moc_new

Mật khẩu như scripts/seminar3: admin lấy từ ODOO_PASSWORD, master từ ODOO_MASTER_PASSWORD hoặc config/odoo.conf.
"""

import argparse
import datetime as dt
import getpass
import json
import os
import random
import sys
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

from bao_cao import PhienWeb, chu, tuoi_no_html  # noqa: E402
from chung import DB_CHINH, URL, QuanLyDb, cai_module, goi, ket_noi, kiem, utc  # noqa: E402
from portal_spike import doc_env  # noqa: E402
from seed_import import GIO_VN, doc_csv  # noqa: E402

DB_DEMO = "pl_demo"
DB_CAM = {DB_CHINH, "pl_demo_clean", "phanlam_seminar3", "phanlam_seminar3_clean"}
THAM_SO_NGUON = "pl_seed_history.nguon"
THAM_SO_KICH_BAN = "pl_demo.kich_ban"
SEED = ROOT / "seed" / "demo"
TIEN_TO = "LS"
HAN_MUC_TOI_THIEU = 15_000_000
GIO_GIAO, GIO_XONG = 8, 15
NGAY_GIAO_TRONG_TUAN = (1, 4)  # thứ Ba, thứ Sáu


def dung(thong_diep, ma=1):
    print(f"\nDỪNG: {thong_diep}", file=sys.stderr)
    sys.exit(ma)


# ---------------------------------------------------------------- database đích


def kiem_ten_db(db, src):
    if db in DB_CAM or db == src:
        dung(f"không chạy trên {db}: chỉ chạy trên pl_demo nhân bản từ {DB_CHINH}", 2)
    if db != DB_DEMO and not db.startswith(DB_DEMO + "_"):
        dung(f"{db} không phải pl_demo: script chỉ ghi vào pl_demo hoặc pl_demo_<tên>", 2)


def tham_so(od, khoa):
    r = od.search_read("ir.config_parameter", [("key", "=", khoa)], ["value"])
    return r[0]["value"] if r else None


def tao_lai(ql, url, db, src):
    if not ql.co(src):
        dung(f"không có database nguồn {src}")
    ql.xoa(db)
    ql.nhan_ban(src, db)
    od = ket_noi(url, db)
    od("ir.config_parameter", "set_param", THAM_SO_NGUON, src)
    print(f"Đã nhân bản {src} thành {db}")
    return od


def kiem_nguon(od, db):
    """db phải là bản nhân bản: có dấu của make_demo_db.py hoặc của --tao-lai. Trả về mô tả nguồn."""
    nguon = tham_so(od, THAM_SO_NGUON)
    if nguon:
        return f"nhân bản từ {nguon} (--tao-lai)"
    if tham_so(od, THAM_SO_KICH_BAN):
        return f"nhân bản từ {DB_CHINH} bằng make_demo_db.py"
    dung(f"không thấy dấu nhân bản ({THAM_SO_KICH_BAN} hoặc {THAM_SO_NGUON}) trong {db}: chạy lại với --tao-lai "
         f"để nhân bản từ {DB_CHINH}", 2)


# ---------------------------------------------------------------- loại trừ


def loai_tru(od):
    """Khách và mã sản phẩm không được đụng: kịch bản demo, khách demo của portal, mã có quy tắc tồn."""
    khach, ma_sp = set(), {r["ma_sp"] for r in doc_csv(SEED / "reorder_rules.csv")}
    kb = tham_so(od, THAM_SO_KICH_BAN)
    if kb:
        kb = json.loads(kb)
        khach |= {v["ref"] for v in kb.get("khach", {}).values() if v.get("ref")}
        ma_sp |= {v["ma"] for v in kb.get("san_pham", {}).values() if v.get("ma")}
    demo = doc_env(ROOT / "portal" / "backend" / ".env.example")
    khach |= {v for k, v in demo.items() if k.startswith("PORTAL_DEMO_") and k.endswith("_REF") and v}
    return khach, ma_sp


# ---------------------------------------------------------------- kế hoạch (chưa ghi gì)


def ngay_giao(den_ngay, so_tuan):
    """Các ngày giao trong so_tuan tuần trước den_ngay (không tính tuần của den_ngay), cũ trước."""
    thu_hai = den_ngay - dt.timedelta(days=den_ngay.weekday())
    ngay = []
    for tuan in range(so_tuan, 0, -1):
        dau = thu_hai - dt.timedelta(weeks=tuan)
        ngay += [dau + dt.timedelta(days=d) for d in NGAY_GIAO_TRONG_TUAN]
    return [d for d in ngay if d < den_ngay]


def lap_ke_hoach(rng, ngay, khach, san_pham, kho_lo):
    """Danh sách đơn: (ngày, khách, [(sản phẩm, số thùng)]). kho_lo: product_id -> [[hạn dùng, số rảnh], ...]
    (sắp theo hạn dùng) để chỉ đặt số hàng FEFO sẽ giữ được cho đúng khách ở ngày giao; trừ dần khi dùng."""
    don = []
    con_khach = list(khach)
    rng.shuffle(con_khach)
    for d in ngay:
        for _ in range(rng.randint(3, 4)):
            if not con_khach:
                return don
            kh = con_khach.pop()
            dong, so_dong = [], rng.randint(2, 3)
            for sp in rng.sample(san_pham, k=len(san_pham)):
                if len(dong) == so_dong:
                    break
                thung = rng.randint(1, 3)
                can = thung * sp["n"]
                # Hạn dùng sớm nhất giao được (pl_fefo_pick): ngày giao + % tối thiểu của khách x thời hạn sản phẩm.
                moc = dt.datetime.combine(d, dt.time(GIO_GIAO)) - dt.timedelta(hours=GIO_VN) + dt.timedelta(
                    days=sp["expiration_time"] * kh["pct"] / 100)
                lo = [x for x in kho_lo.get(sp["id"], []) if x[0] >= moc]
                if sum(x[1] for x in lo) < can:
                    continue
                for x in lo:  # FEFO: lô hạn sớm trước
                    lay = min(x[1], can)
                    x[1] -= lay
                    can -= lay
                    if not can:
                        break
                dong.append((sp, thung))
            if dong:
                don.append((d, kh, dong))
    return don


def nhom_tra(rng, ke_hoach, den_ngay):
    """Quyết định trước đơn nào được thu, ngày thu. Hạn = ngày giao + số ngày của điều khoản (Trả ngay = 0).
    Trả ngay: thu ngay ngày giao (vài đơn để nợ). Đã quá hạn: một nửa thu trước hạn. Chưa đến hạn: ít đơn trả sớm."""
    thu = []
    for d, kh, _ in ke_hoach:
        han = d + dt.timedelta(days=kh["ngay_tt"])
        if kh["ngay_tt"] == 0:
            ngay_thu = d if rng.random() < 0.75 else None
        elif han < den_ngay:
            ngay_thu = d + dt.timedelta(days=rng.randint(1, kh["ngay_tt"])) if rng.random() < 0.5 else None
        else:
            ngay_thu = d + dt.timedelta(days=rng.randint(1, max(1, (den_ngay - d).days - 1))) \
                if rng.random() < 0.2 else None
        thu.append(min(ngay_thu, den_ngay - dt.timedelta(days=1)) if ngay_thu else None)
    # Bảo đảm mỗi nhóm có ít nhất 3 hóa đơn: quá hạn thiếu thì bỏ thu ở các đơn đã quá hạn sớm nhất.
    qua_han = [i for i, (d, kh, _) in enumerate(ke_hoach) if d + dt.timedelta(days=kh["ngay_tt"]) < den_ngay]
    while sum(thu[i] is None for i in qua_han) < 3 and any(thu[i] for i in qua_han):
        thu[next(i for i in qua_han if thu[i])] = None
    return thu


# ---------------------------------------------------------------- ghi vào Odoo


def giao_don(od, d, kh, dong, kho_id, stt):
    """Tạo, xác nhận, giao một đơn ở ngày d. Trả về (so_id, tên, số dòng giao thiếu)."""
    so_id = od("sale.order", "create", {
        "partner_id": kh["id"], "warehouse_id": kho_id, "client_order_ref": f"{TIEN_TO}{d:%Y%m%d}-{stt:02d}",
        "date_order": utc(d, GIO_GIAO - 1), "commitment_date": utc(d, GIO_GIAO),
        "order_line": [(0, 0, {"product_id": sp["id"], "product_uom_qty": thung * sp["n"],
                               "product_packaging_id": sp["thung_id"]}) for sp, thung in dong]})
    goi(od, "sale.order", "action_confirm", [so_id])
    so = od("sale.order", "read", [so_id], fields=["name", "state", "picking_ids"])[0]
    kiem(so["state"] == "sale", f"{so['name']} không xác nhận được ({so['state']}), có thể bị giữ công nợ")
    # Odoo ghi date_order = lúc bấm xác nhận: lùi lại.
    od("sale.order", "write", [so_id], {"date_order": utc(d, GIO_GIAO - 1)})
    thieu = 0
    for pk in so["picking_ids"]:
        goi(od, "stock.picking", "action_assign", [pk])
        moves = od.search_read("stock.move", [("picking_id", "=", pk)], ["product_uom_qty", "quantity"])
        thieu += sum(m["quantity"] < m["product_uom_qty"] for m in moves)
        co = [m["id"] for m in moves if m["quantity"] > 0]
        kiem(co, f"{so['name']}: không giữ được dòng nào")
        od("stock.move", "write", co, {"picked": True})
        ctx = {"force_period_date": d.isoformat(), "skip_backorder": True, "picking_ids_not_to_backorder": [pk],
               "skip_expired": True}
        res = goi(od, "stock.picking", "button_validate", [pk], context=ctx)
        kiem(not isinstance(res, dict) or not res.get("res_model"), f"{so['name']}: Odoo mở wizard {res}")
        p = od("stock.picking", "read", [pk], fields=["name", "state", "move_ids", "move_line_ids"])[0]
        kiem(p["state"] == "done", f"{p['name']} đang {p['state']}")
        # Odoo ghi ngày hoàn tất = bây giờ: lùi về ngày giao.
        xong = utc(d, GIO_XONG)
        # Ngày dự kiến đã là ngày giao (theo commitment_date); Odoo không cho sửa ngày dự kiến của phiếu đã xong.
        od("stock.picking", "write", [pk], {"date_done": xong})
        od("stock.move", "write", p["move_ids"], {"date": xong})
        od("stock.move.line", "write", p["move_line_ids"], {"date": xong})
    return so_id, so["name"], thieu


def lap_hoa_don(od, so_id, d):
    ctx = {"active_model": "sale.order", "active_ids": [so_id], "active_id": so_id}
    wiz = od("sale.advance.payment.inv", "create", {"advance_payment_method": "delivered"}, context=ctx)
    goi(od, "sale.advance.payment.inv", "create_invoices", [wiz], context=ctx)
    hd = od("sale.order", "read", [so_id], fields=["invoice_ids"])[0]["invoice_ids"]
    kiem(len(hd) == 1, f"đơn {so_id} có {len(hd)} hóa đơn")
    od("account.move", "write", hd, {"invoice_date": d.isoformat()})
    goi(od, "account.move", "action_post", hd)
    return od("account.move", "read", hd, fields=["name", "invoice_date_due", "amount_total", "state"])[0] | {"id": hd[0]}


def thu_tien(od, hd_id, ngay):
    ctx = {"active_model": "account.move", "active_ids": [hd_id]}
    wiz = od("account.payment.register", "create", {"payment_date": ngay.isoformat()}, context=ctx)
    goi(od, "account.payment.register", "action_create_payments", [wiz], context=ctx)


# ---------------------------------------------------------------- đọc và tóm tắt


def doc_du_lieu(od, khach_bo, ma_bo):
    kh_seed = {r["ma_kh"]: r for r in doc_csv(SEED / "khach_hang.csv")}
    ten_tt = {t["id"]: t["name"] for t in od.search_read("account.payment.term", [], ["name"])}
    khach = []
    for k in od.search_read("res.partner", [("ref", "in", sorted(kh_seed)), ("parent_id", "=", False)],
                            ["ref", "name", "credit_limit", "pl_min_shelf_life_pct", "property_payment_term_id"],
                            order="ref"):
        if k["ref"] in khach_bo or (k["credit_limit"] and k["credit_limit"] < HAN_MUC_TOI_THIEU):
            continue
        ngay_tt = int(kh_seed[k["ref"]]["han_thanh_toan_ngay"] or 0)
        tt = ten_tt.get(k["property_payment_term_id"][0]) if k["property_payment_term_id"] else "Trả ngay"
        khach.append({"id": k["id"], "ref": k["ref"], "name": k["name"], "pct": k["pl_min_shelf_life_pct"] or 0,
                      "ngay_tt": ngay_tt, "dieu_khoan": tt})
    sp = []
    thung = {r["product_id"][0]: r for r in od.search_read("product.packaging", [("name", "=like", "Thùng %")],
                                                           ["product_id", "qty"])}
    for p in od.search_read("product.product", [("default_code", "!=", False)],
                            ["default_code", "expiration_time"], order="default_code"):
        if p["default_code"] in ma_bo or p["id"] not in thung:
            continue
        sp.append({"id": p["id"], "ma": p["default_code"], "expiration_time": p["expiration_time"] or 0,
                   "n": thung[p["id"]]["qty"], "thung_id": thung[p["id"]]["id"]})
    kho_lo = {}
    ten_lo = {}
    for q in od.search_read("stock.quant", [("location_id.usage", "=", "internal"), ("lot_id", "!=", False),
                                            ("product_id", "in", [x["id"] for x in sp])],
                            ["product_id", "lot_id", "quantity", "reserved_quantity"], order="id"):
        ten_lo.setdefault(q["lot_id"][0], None)
        kho_lo.setdefault(q["product_id"][0], {}).setdefault(q["lot_id"][0], 0)
        kho_lo[q["product_id"][0]][q["lot_id"][0]] += q["quantity"] - q["reserved_quantity"]
    han = {r["id"]: dt.datetime.fromisoformat(r["expiration_date"]) for r in od.search_read(
        "stock.lot", [("id", "in", list(ten_lo))], ["expiration_date"]) if r["expiration_date"]}
    kho_lo = {pid: sorted([[han[l], q] for l, q in lo.items() if l in han and q > 0]) for pid, lo in kho_lo.items()}
    return khach, sp, kho_lo


def tom_tat(od, den_ngay):
    hd = od.search_read("account.move", [("move_type", "=", "out_invoice"), ("state", "=", "posted"),
                                         ("invoice_origin", "!=", False)],
                        ["name", "invoice_origin", "invoice_date", "invoice_date_due", "amount_total",
                         "amount_residual", "payment_state", "partner_id"], order="invoice_date, name")
    so_ls = {s["name"] for s in od.search_read("sale.order", [("client_order_ref", "=like", f"{TIEN_TO}%")], ["name"])}
    hd = [h for h in hd if h["invoice_origin"] in so_ls]
    nhom = {"Đã trả": [], "Chưa đến hạn": [], "Quá hạn": []}
    for h in hd:
        if h["payment_state"] in ("paid", "in_payment"):
            nhom["Đã trả"].append(h)
        elif dt.date.fromisoformat(h["invoice_date_due"]) >= den_ngay:
            nhom["Chưa đến hạn"].append(h)
        else:
            nhom["Quá hạn"].append(h)
    return hd, nhom


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--db", default=DB_DEMO)
    p.add_argument("--src", default=DB_CHINH, help="nguồn khi --tao-lai (mặc định %(default)s)")
    p.add_argument("--tao-lai", action="store_true", help="xóa --db rồi nhân bản lại từ --src")
    p.add_argument("--so-tuan", type=int, default=5, choices=range(4, 7), metavar="4..6")
    p.add_argument("--den-ngay", type=dt.date.fromisoformat, default=dt.date.today(),
                   help="lịch sử kết thúc trước ngày này, cũng là ngày tính quá hạn (mặc định hôm nay)")
    p.add_argument("--seed", type=int, default=336, help="hạt giống ngẫu nhiên (mặc định %(default)s)")
    args = p.parse_args()
    url = args.url.rstrip("/")
    kiem_ten_db(args.db, args.src)
    if not os.environ.get("ODOO_PASSWORD"):
        os.environ["ODOO_PASSWORD"] = getpass.getpass("Mật khẩu Odoo của admin: ")
    ql = QuanLyDb(url)
    if args.tao_lai:
        od = tao_lai(ql, url, args.db, args.src)
    else:
        if not ql.co(args.db):
            dung(f"chưa có {args.db}: chạy với --tao-lai để nhân bản từ {args.src}")
        od = ket_noi(url, args.db)
    print(f"{args.db}: {kiem_nguon(od, args.db)}")
    vua_cai = cai_module(od, "account_financial_report")
    if vua_cai:
        print(f"Đã cài {', '.join(vua_cai)}")

    am_truoc = od("stock.quant", "search_count", [("location_id.usage", "=", "internal"), ("quantity", "<", 0)])
    da_co = od("sale.order", "search_count", [("client_order_ref", "=like", f"{TIEN_TO}%")])
    if da_co:
        print(f"Đã có {da_co} đơn lịch sử ({TIEN_TO}...), không tạo thêm")
    else:
        khach_bo, ma_bo = loai_tru(od)
        khach, sp, kho_lo = doc_du_lieu(od, khach_bo, ma_bo)
        rng = random.Random(args.seed)
        ngay = ngay_giao(args.den_ngay, args.so_tuan)
        ke_hoach = lap_ke_hoach(rng, ngay, khach, sp, kho_lo)
        thu = nhom_tra(rng, ke_hoach, args.den_ngay)
        kiem(ke_hoach, "không lập được đơn nào (hết hàng rảnh?)")
        print(f"Kế hoạch: {len(ke_hoach)} đơn, {len(ngay)} ngày giao từ {ngay[0]} đến {ngay[-1]}, "
              f"{len({k['ref'] for _, k, _ in ke_hoach})} khách, bỏ qua {len(khach_bo)} khách và {len(ma_bo)} mã")
        kho_id = od.search_read("stock.warehouse", [("code", "=", "PL")], ["id"])[0]["id"]
        stt = {}
        thieu_tong = 0
        for (d, kh, dong), ngay_thu in zip(ke_hoach, thu):
            stt[d] = stt.get(d, 0) + 1
            so_id, ten, thieu = giao_don(od, d, kh, dong, kho_id, stt[d])
            thieu_tong += thieu
            hd = lap_hoa_don(od, so_id, d)
            if ngay_thu:
                thu_tien(od, hd["id"], ngay_thu)
            print(f"  {d} {ten} {kh['ref']} ({kh['dieu_khoan']}): {hd['name']} {hd['amount_total']:,.0f} đ, "
                  f"hạn {hd['invoice_date_due']}" + (f", thu {ngay_thu}" if ngay_thu else "")
                  + (f", giao thiếu {thieu} dòng" if thieu else ""))
        if thieu_tong:
            print(f"Giao thiếu {thieu_tong} dòng (FEFO giữ được ít hơn kế hoạch), hóa đơn theo số đã giao")

    am_sau = od("stock.quant", "search_count", [("location_id.usage", "=", "internal"), ("quantity", "<", 0)])
    hd, nhom = tom_tat(od, args.den_ngay)
    print(f"\nTính tại {args.den_ngay}: {len(hd)} hóa đơn lịch sử")
    print("| Nhóm | Số hóa đơn | Tổng tiền | Còn phải thu |")
    print("| --- | --- | --- | --- |")
    for ten, ds in nhom.items():
        print(f"| {ten} | {len(ds)} | {sum(h['amount_total'] for h in ds):,.0f} | "
              f"{sum(h['amount_residual'] for h in ds):,.0f} |")
    kiem(am_sau == am_truoc == 0, f"tồn âm: trước {am_truoc}, sau {am_sau} quant")
    kiem(all(len(ds) >= 3 for ds in nhom.values()), "mỗi nhóm cần ít nhất 3 hóa đơn")
    print("Tồn âm: 0 quant")

    # Báo cáo tuổi nợ (OCA) mở như người dùng: phải có các khách quá hạn với số còn nợ.
    phien = PhienWeb(url, args.db, "admin", os.environ["ODOO_PASSWORD"])
    t = chu(tuoi_no_html(phien, args.den_ngay))
    thay = [h["partner_id"][1] for h in nhom["Quá hạn"] if h["partner_id"][1] in t]
    kiem(len(thay) == len(nhom["Quá hạn"]), f"báo cáo tuổi nợ thiếu khách quá hạn: thấy {len(thay)}/"
         f"{len(nhom['Quá hạn'])}")
    print(f"Báo cáo tuổi nợ ngày {args.den_ngay}: có đủ {len(thay)} khách quá hạn")
    print("PASS")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        sys.exit(f"FAIL: {e}")
    except xmlrpc.client.Fault as e:
        dong = [d for d in e.faultString.strip().splitlines() if d.strip()]
        sys.exit(f"Lỗi từ Odoo: {dong[-1] if dong else e.faultString}")
