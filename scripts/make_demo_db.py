#!/usr/bin/env python3
"""Tạo database demo cuối kỳ pl_demo từ pl_moc, nạp dữ liệu kịch bản, rồi lưu bản sạch pl_demo_clean.

pl_moc chỉ được đọc và nhân bản, không bị ghi. Trên pl_demo, script làm:

1. Hạn dùng tương đối: dời hạn dùng (expiration_date, kéo theo removal/alert/use date) của mọi lô thêm một số
   ngày, để "ngày giao" của bộ seed (ngày mốc) thành ngày mai so với ngày chạy script, hoặc ngày --ngay-giao. Chạy lại script trước buổi
   báo cáo thì hạn dùng vẫn đúng như lúc thiết kế.
2. Đơn trong ngày: xác nhận 80 đơn bán của seed (trừ đơn 081 quá tải một xe, để nháp), Delivery Date 08:00 ngày
   mai, giữ hàng FEFO. Sau bước này tồn dự báo của 15 mã nhóm A xuống dưới Min.
3. Tài khoản demo: tạo thu_kho, dieu_phoi, ke_toan, quan_ly_kho; đặt chung mật khẩu DEMO_PASSWORD cho giam_doc, nv_mua_hang,
   nv_kinh_doanh, ql_ban_hang, thu_kho, dieu_phoi, ke_toan, quan_ly_kho, may_quet_kho (chỉ trên pl_demo). Tài khoản portal
   của khách lấy theo portal/backend/.env.example (scripts/portal_spike.py).
4. Khách của kịch bản: gán Salesperson = nv_kinh_doanh. Khách vượt hạn mức có sẵn 2 hóa đơn chưa thu (1 quá hạn).
5. Báo giá nhập sẵn cho NVKD: khách vượt hạn mức, tạp hóa (lô cận date + 1 mã thiếu hàng), khách sạn (FEFO).
6. Ghi tóm tắt kịch bản vào tham số hệ thống pl_demo.kich_ban (scripts/check_demo.py đọc lại).

Cuối cùng nhân bản pl_demo thành pl_demo_clean (dùng cho scripts/reset_demo_db.py).

    python scripts/make_demo_db.py            # dừng nếu pl_demo hoặc pl_demo_clean đã có
    python scripts/make_demo_db.py --force    # xóa và tạo lại cả hai
    python scripts/make_demo_db.py --ngay-giao 2026-12-28 --src pl_moc_new --dir <bộ seed>   # ngày giao cố định

Mặc định ngày giao là ngày mai. --ngay-giao đặt ngày khác (không sớm hơn ngày mai); --dir là bộ seed đã nạp vào
database nguồn, để biết ngày mốc và số đơn.

Mật khẩu: admin lấy từ ODOO_PASSWORD, master từ ODOO_MASTER_PASSWORD hoặc config/odoo.conf (như scripts/seminar3),
mật khẩu chung của tài khoản demo từ DEMO_PASSWORD; thiếu biến nào thì hỏi.
"""

import argparse
import datetime as dt
import getpass
import json
import os
import sys
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

from chung import DB_CHINH, URL, QuanLyDb, goi, ket_noi, kiem, utc  # noqa: E402
from portal_spike import doc_env  # noqa: E402
from seed_import import GIO_DAT_HANG, doc_csv  # noqa: E402
from setup_purchase import GIAM_DOC, NV_MUA, nhom_mong_doi, res_id  # noqa: E402
from setup_roles import DIEU_PHOI, KE_TOAN, QUAN_LY_KHO, THU_KHO, TAI_KHOAN as TAI_KHOAN_VAI_TRO  # noqa: E402
from setup_sales import NV_KINH_DOANH, QL_BAN_HANG  # noqa: E402

DB_DEMO = "pl_demo"
DB_CLEAN = "pl_demo_clean"
# Không bao giờ ghi đè hay xóa các database này.
DB_CAM = {DB_CHINH, "phanlam_seminar3", "phanlam_seminar3_clean"}
SEED = ROOT / "seed" / "demo"
TEN_CONG_TY = "Công ty Phan Lâm"  # hiện trên hóa đơn, phiếu xếp hàng, /scan; database mới dựng để "My Company"
THAM_SO = "pl_demo.kich_ban"
MAY_QUET = "may_quet_kho"
# Kế toán, thủ kho, điều phối: đúng tên và nhóm quyền của setup_roles.py, tạo trên pl_demo nếu pl_moc chưa có.
TAI_KHOAN_MOI = {login: (ten, nhom) for login, (ten, _, nhom, _) in TAI_KHOAN_VAI_TRO.items()}
DANG_NHAP_DEMO = [GIAM_DOC, NV_MUA, NV_KINH_DOANH, QL_BAN_HANG, THU_KHO, DIEU_PHOI, KE_TOAN, QUAN_LY_KHO,
                 MAY_QUET]

# ---------------------------------------------------------------- dữ liệu kịch bản (mã trong seed/demo)
SP_MUA = "NCC01-0054"      # bước 1-4: mã nhóm A của Wilmar, xuống dưới Min sau các đơn trong ngày
SP_FEFO = "NCC01-0064"     # bước 8: Bột Nếp Meizan, 3 lô ở cùng một ô (45,6% / 68,6% / 94,2% hạn dùng lúc giao)
SP_THIEU = "NCC02-0064"    # bước 11: Tea+ Ô Long Chanh Yuzu, chỉ còn 9 thùng đạt hạn của tạp hóa
SP_MINIMART = "NCC02-0002"  # bước 6: Aquafina 1500, NVKD gõ tay
SP_VUOT = "NCC01-0154"     # bước 7: gạo ST25 cho khách vượt hạn mức
SP_PORTAL = "NCC01-0172"   # bước 5: nước rửa chén, khách sạn đặt trên portal
KH_TAP_HOA = "KH0007"      # tạp hóa, trả ngay, hạn dùng tối thiểu 30%
KH_KHACH_SAN = "KH0070"    # khách sạn, 30 ngày, 60%
KH_MINIMART = "KH0016"     # minimart thường, 15 ngày, hạn mức 52 tr
KH_VUOT = "KH0018"         # minimart, 15 ngày, hạn mức 49 tr: có nợ cũ (1 hóa đơn quá hạn)
THUNG = {"fefo": 1, "thieu": 12, "minimart": 10, "vuot": 20, "portal": 5}
DON_081 = "-081"  # đơn quá tải một xe của seed: để nháp, không vào tuyến


def ngay_mai(hom_nay):
    return hom_nay + dt.timedelta(days=1)


def dt_odoo(s):
    return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------- các bước nạp dữ liệu

def doi_han_dung(od, so_ngay):
    """Cộng so_ngay vào hạn dùng của mọi lô. Ghi theo nhóm cùng hạn để ít lời gọi."""
    nhom = {}
    for l in od.search_read("stock.lot", [("expiration_date", "!=", False)], ["expiration_date"]):
        moi = (dt_odoo(l["expiration_date"]) + dt.timedelta(days=so_ngay)).strftime("%Y-%m-%d %H:%M:%S")
        nhom.setdefault(moi, []).append(l["id"])
    for han, ids in nhom.items():
        od("stock.lot", "write", ids, {"expiration_date": han})
    return sum(len(v) for v in nhom.values())


def xac_nhan_don_trong_ngay(od, ngay_giao, seed):
    don_seed = sorted({r["so_don"] for r in doc_csv(seed / "don_ban.csv")})
    don = od.search_read("sale.order", [("client_order_ref", "in", don_seed)], ["state", "client_order_ref"])
    kiem(len(don) == len(don_seed), f"có {len(don)}/{len(don_seed)} đơn của seed: chạy seed_import --orders")
    kiem(all(d["state"] in ("draft", "sent") for d in don), "đơn của seed đã xác nhận trong database nguồn")
    ids = [d["id"] for d in don if not d["client_order_ref"].endswith(DON_081)]
    od("sale.order", "write", ids, {"commitment_date": utc(ngay_giao, GIO_DAT_HANG)})
    goi(od, "sale.order", "action_confirm", ids)
    phieu = od.search_read("stock.picking", [("sale_id", "in", ids), ("picking_type_code", "=", "outgoing")],
                           ["state"])
    chua = [p["id"] for p in phieu if p["state"] != "assigned"]
    if chua:
        goi(od, "stock.picking", "action_assign", chua)
        phieu = od.search_read("stock.picking", [("id", "in", [p["id"] for p in phieu])], ["state"])
    ready = sum(p["state"] == "assigned" for p in phieu)
    kiem(ready == len(ids) == len(phieu), f"{ready}/{len(ids)} phiếu xuất của đơn trong ngày Ready")
    return len(ids)


def tai_khoan_demo(od, mat_khau):
    """Tạo tài khoản mới, đặt mật khẩu chung cho mọi tài khoản demo. Trả về {login: id}."""
    uid = {}
    for login, (ten, xmlids) in TAI_KHOAN_MOI.items():
        nhom = [res_id(od, x) for x in xmlids]
        co = od.search_read("res.users", [("login", "=", login), ("active", "in", [True, False])], ["groups_id"])
        if co:
            if set(co[0]["groups_id"]) != nhom_mong_doi(od, xmlids):
                od("res.users", "write", [co[0]["id"]], {"groups_id": [(6, 0, nhom)], "active": True})
            uid[login] = co[0]["id"]
        else:
            uid[login] = od("res.users", "create", {"name": ten, "login": login, "email": f"{login}@example.com",
                                                    "groups_id": [(6, 0, nhom)]})
    for login in DANG_NHAP_DEMO:
        u = od("res.users", "search", [("login", "=", login), ("active", "=", True)])
        kiem(u, f"không có tài khoản {login} trên pl_demo (chạy setup_purchase.py, setup_sales.py, setup_barcode.py "
                f"trên {DB_CHINH})")
        od("res.users", "write", u, {"password": mat_khau, "tz": "Asia/Ho_Chi_Minh"})  # giờ trên bản in, /scan
        uid[login] = u[0]
    return uid


def khach(od, ref):
    k = od.search_read("res.partner", [("ref", "=", ref), ("parent_id", "=", False)],
                       ["name", "credit_limit", "use_partner_credit_limit", "pl_min_shelf_life_pct",
                        "property_payment_term_id", "partner_latitude", "partner_longitude"])
    kiem(k, f"không có khách {ref}")
    kiem(k[0]["partner_latitude"] or k[0]["partner_longitude"], f"khách {ref} chưa có tọa độ")
    return k[0]


def san_pham(od, ma):
    sp = od.search_read("product.product", [("default_code", "=", ma)],
                        ["default_code", "display_name", "barcode", "expiration_time", "lst_price"])
    kiem(sp, f"không có sản phẩm {ma}")
    goi_thung = od.search_read("product.packaging", [("product_id", "=", sp[0]["id"])], ["qty"], order="qty desc")
    sp[0]["n"] = goi_thung[0]["qty"] if goi_thung else 1
    sp[0]["thung_id"] = goi_thung[0]["id"] if goi_thung else False
    return sp[0]


def dong_don(sp, thung):
    return (0, 0, {"product_id": sp["id"], "product_uom_qty": thung * sp["n"], "product_packaging_id": sp["thung_id"]})


def bao_gia(od, kh, nv_id, ngay_giao, dong, ghi_chu):
    so_id = od("sale.order", "create", {"partner_id": kh["id"], "user_id": nv_id, "note": ghi_chu,
                                        "commitment_date": utc(ngay_giao, GIO_DAT_HANG), "order_line": dong})
    return od("sale.order", "read", [so_id], fields=["name", "amount_total"])[0]


def hoa_don_cu(od, kh, sp, so_tien, ngay_hd, ngay_den_han):
    """Hóa đơn đã post, chưa thu: một dòng hàng, số lượng chọn để tổng tiền gần so_tien."""
    hd = od("account.move", "create", {
        "move_type": "out_invoice", "partner_id": kh["id"], "invoice_date": ngay_hd.isoformat(),
        "invoice_date_due": ngay_den_han.isoformat(), "invoice_payment_term_id": False,
        "invoice_line_ids": [(0, 0, {"product_id": sp["id"], "quantity": sp["n"]})],
    })
    mot_thung = od("account.move", "read", [hd], fields=["amount_total"])[0]["amount_total"]
    so_thung = max(1, round(so_tien / mot_thung))
    line = od.search_read("account.move.line", [("move_id", "=", hd), ("display_type", "=", "product")], ["id"])
    od("account.move", "write", [hd], {"invoice_line_ids": [(1, line[0]["id"], {"quantity": so_thung * sp["n"]})],
                                       "invoice_date_due": ngay_den_han.isoformat()})
    goi(od, "account.move", "action_post", [hd])
    return od("account.move", "read", [hd], fields=["name", "amount_residual", "invoice_date_due"])[0]


def lo_cua(od, sp_id):
    """Lô còn tồn trong kho của sản phẩm, hạn gần trước: [{name, han, sl, o}]."""
    q = od.search_read("stock.quant", [("product_id", "=", sp_id), ("location_id.usage", "=", "internal"),
                                       ("quantity", ">", 0)], ["lot_id", "quantity", "location_id"])
    lot = {l["id"]: l for l in od("stock.lot", "read", [x["lot_id"][0] for x in q], fields=["name", "expiration_date"])}
    return sorted((dict(name=lot[x["lot_id"][0]]["name"], han=lot[x["lot_id"][0]]["expiration_date"], sl=x["quantity"],
                        o=x["location_id"][1]) for x in q), key=lambda r: r["han"])


def con_pct(han, giao, ngay_han):
    return (dt_odoo(han) - giao).total_seconds() / 86400 / ngay_han * 100


# ---------------------------------------------------------------- dựng pl_demo

def nap_kich_ban(od, hom_nay, ngay_giao, mat_khau, seed=SEED):
    giao = dt_odoo(utc(ngay_giao, GIO_DAT_HANG))
    ngay_moc = dt.date.fromisoformat(doc_csv(seed / "don_ban.csv")[0]["ngay"])
    so_ngay = (ngay_giao - ngay_moc).days
    print(f"Ngày chạy {hom_nay:%d/%m/%Y}, ngày giao {ngay_giao:%d/%m/%Y}; ngày mốc của seed {ngay_moc:%d/%m/%Y}")

    kho = od.search_read("stock.warehouse", [], ["code", "reception_steps", "delivery_steps"])
    kiem(len(kho) == 1, f"cần đúng 1 kho, có {len(kho)}")
    print(f"Kho {kho[0]['code']}: nhập {kho[0]['reception_steps']}, xuất {kho[0]['delivery_steps']} (giữ như {DB_CHINH})")

    od("res.company", "write", od("res.company", "search", [], limit=1), {"name": TEN_CONG_TY})
    n = doi_han_dung(od, so_ngay)
    print(f"1. Dời hạn dùng {n} lô thêm {so_ngay} ngày")
    n = xac_nhan_don_trong_ngay(od, ngay_giao, seed)
    print(f"2. Xác nhận {n} đơn trong ngày, giao {ngay_giao:%d/%m/%Y} 08:00, phiếu xuất đều Ready")

    uid = tai_khoan_demo(od, mat_khau)
    print(f"3. Tài khoản demo ({len(DANG_NHAP_DEMO)}) đặt mật khẩu DEMO_PASSWORD: {', '.join(DANG_NHAP_DEMO)}")
    # Admin và kế toán thấy menu Journal Entries (như seminar 3).
    g = res_id(od, "account.group_account_user")
    od("res.users", "write", [od.uid], {"groups_id": [(4, g)]})

    portal = doc_env(ROOT / "portal" / "backend" / ".env.example")
    ref_portal = portal.get("PORTAL_DEMO_KHACH_SAN_REF")
    kiem(ref_portal, "portal/backend/.env.example thiếu PORTAL_DEMO_KHACH_SAN_REF: chạy scripts/portal_spike.py")
    kh = {"tap_hoa": khach(od, KH_TAP_HOA), "khach_san": khach(od, KH_KHACH_SAN), "minimart": khach(od, KH_MINIMART),
          "vuot": khach(od, KH_VUOT), "portal": khach(od, ref_portal)}
    od("res.partner", "write", [k["id"] for k in kh.values()], {"user_id": uid[NV_KINH_DOANH]})
    u_portal = od.search_read("res.users", [("login", "=", portal.get("PORTAL_DEMO_KHACH_SAN_LOGIN")),
                                            ("share", "=", True)], ["id"])
    kiem(u_portal, f"chưa có user portal {portal.get('PORTAL_DEMO_KHACH_SAN_LOGIN')}: chạy scripts/portal_spike.py")
    print(f"4. Salesperson = {NV_KINH_DOANH} cho " + ", ".join(f"{k['name']}" for k in kh.values()))

    sp = {"mua": san_pham(od, SP_MUA), "fefo": san_pham(od, SP_FEFO), "thieu": san_pham(od, SP_THIEU),
          "minimart": san_pham(od, SP_MINIMART), "vuot": san_pham(od, SP_VUOT), "portal": san_pham(od, SP_PORTAL)}

    # Bước 1: mã nhóm A phải xuống dưới Min, chưa có RFQ.
    op = od.search_read("stock.warehouse.orderpoint", [("product_id", "=", sp["mua"]["id"])],
                        ["product_min_qty", "product_max_qty", "qty_forecast", "qty_to_order", "trigger"])
    kiem(op and op[0]["qty_forecast"] < op[0]["product_min_qty"] and op[0]["qty_to_order"] > 0,
         f"{SP_MUA} chưa xuống dưới Min: {op}")
    kiem(not od("purchase.order", "search", []), "database nguồn đã có đơn mua")
    duoi_min = sum(o["qty_forecast"] < o["product_min_qty"] for o in od.search_read(
        "stock.warehouse.orderpoint", [], ["qty_forecast", "product_min_qty"]))

    # Bước 8: 3 lô của mã FEFO, lô gần nhất đạt 30% nhưng không đạt 60%, lô giữa đạt 60%.
    lo = lo_cua(od, sp["fefo"]["id"])
    pct = [con_pct(l["han"], giao, sp["fefo"]["expiration_time"]) for l in lo]
    kiem(len(lo) == 3 and len({l["o"] for l in lo}) == 1, f"{SP_FEFO} cần 3 lô cùng một ô: {lo}")
    kiem(30 <= pct[0] < 60 <= pct[1], f"{SP_FEFO}: hạn dùng còn lại lúc giao {pct}")
    kiem(lo[0]["sl"] >= THUNG["fefo"] * sp["fefo"]["n"] and lo[1]["sl"] >= THUNG["fefo"] * sp["fefo"]["n"],
         f"{SP_FEFO}: lô không đủ {THUNG['fefo']} thùng")
    # Bước 11: mã thiếu hàng, mọi lô đạt 30% lúc giao; tạp hóa đặt nhiều hơn tồn.
    lo_thieu = lo_cua(od, sp["thieu"]["id"])
    kiem(lo_thieu and all(con_pct(l["han"], giao, sp["thieu"]["expiration_time"]) >= 35 for l in lo_thieu),
         f"{SP_THIEU}: có lô dưới 35% lúc giao")
    co_thung = sum(l["sl"] for l in lo_thieu) / sp["thieu"]["n"]
    kiem(co_thung < THUNG["thieu"], f"{SP_THIEU} còn {co_thung:g} thùng, không thiếu so với {THUNG['thieu']}")

    # Nợ cũ của khách vượt hạn mức: tổng = hạn mức - nửa đơn mới, 40% đã quá hạn.
    nv = uid[NV_KINH_DOANH]
    bg_vuot = bao_gia(od, kh["vuot"], nv, ngay_giao, [dong_don(sp["vuot"], THUNG["vuot"])],
                      "Khách đặt qua điện thoại")
    no = kh["vuot"]["credit_limit"] - bg_vuot["amount_total"] / 2
    hd1 = hoa_don_cu(od, kh["vuot"], sp["vuot"], no * 0.4, hom_nay - dt.timedelta(days=30),
                     hom_nay - dt.timedelta(days=15))
    hd2 = hoa_don_cu(od, kh["vuot"], sp["vuot"], no * 0.6, hom_nay - dt.timedelta(days=5),
                     hom_nay + dt.timedelta(days=10))
    cong_no = od("res.partner", "read", [kh["vuot"]["id"]], fields=["credit"])[0]["credit"]
    kiem(cong_no < kh["vuot"]["credit_limit"] < cong_no + bg_vuot["amount_total"],
         f"công nợ {cong_no:,.0f} + đơn {bg_vuot['amount_total']:,.0f} phải vượt hạn mức {kh['vuot']['credit_limit']:,.0f}")
    print(f"5. {kh['vuot']['name']}: nợ cũ {hd1['name']} (quá hạn từ {hd1['invoice_date_due']}) "
          f"{hd1['amount_residual']:,.0f} + {hd2['name']} {hd2['amount_residual']:,.0f} = {cong_no:,.0f} đ, "
          f"hạn mức {kh['vuot']['credit_limit']:,.0f} đ")

    bg_th = bao_gia(od, kh["tap_hoa"], nv, ngay_giao,
                    [dong_don(sp["fefo"], THUNG["fefo"]), dong_don(sp["thieu"], THUNG["thieu"])],
                    "Khách đặt qua điện thoại")
    bg_ks = bao_gia(od, kh["khach_san"], nv, ngay_giao, [dong_don(sp["fefo"], THUNG["fefo"])],
                    "Khách đặt qua điện thoại")
    print(f"6. Báo giá nhập sẵn của {NV_KINH_DOANH}: {bg_vuot['name']} {kh['vuot']['name']} "
          f"{bg_vuot['amount_total']:,.0f} đ; {bg_th['name']} {kh['tap_hoa']['name']}; "
          f"{bg_ks['name']} {kh['khach_san']['name']}")

    kb = {
        "ngay_chay": hom_nay.isoformat(), "ngay_giao": ngay_giao.isoformat(), "doi_han_ngay": so_ngay,
        "khach": {k: {"id": v["id"], "ref": r, "ten": v["name"]} for (k, v), r in zip(
            kh.items(), [KH_TAP_HOA, KH_KHACH_SAN, KH_MINIMART, KH_VUOT, ref_portal])},
        "san_pham": {k: {"id": v["id"], "ma": v["default_code"],
                         "ten": v["display_name"], "barcode": v["barcode"], "n": v["n"]} for k, v in sp.items()},
        "thung": THUNG,
        "bao_gia": {"vuot": bg_vuot["name"], "tap_hoa": bg_th["name"], "khach_san": bg_ks["name"]},
        "no_cu": [hd1["name"], hd2["name"]],
        "lo_fefo": [l["name"] for l in lo], "o_fefo": lo[0]["o"],
        "thieu_co_thung": co_thung,
        # HSD in trên thùng nước mắm nhận ở bước 3: sản xuất 30 ngày trước ngày chạy script.
        "hsd_nhan": (hom_nay + dt.timedelta(days=sp["mua"]["expiration_time"] - 30)).isoformat(),
    }
    od("ir.config_parameter", "set_param", THAM_SO, json.dumps(kb, ensure_ascii=False))

    # Bảng tra cứu cho người demo.
    print("\n=== Bảng tra cứu kịch bản")
    print(f"Bước 1-4  {sp['mua']['display_name']} (mã vạch {sp['mua']['barcode']}): Min {op[0]['product_min_qty']:g}, "
          f"dự báo {op[0]['qty_forecast']:g}, cần đặt {op[0]['qty_to_order']:g} ({duoi_min} mã nhóm A dưới Min)")
    print(f"          HSD in trên thùng khi nhận: {dt.date.fromisoformat(kb['hsd_nhan']):%d/%m/%Y}")
    print(f"Bước 5    portal: {kh['portal']['name']} đặt {THUNG['portal']} thùng {sp['portal']['display_name']}")
    print(f"Bước 6    {kh['minimart']['name']} ({KH_MINIMART}): {THUNG['minimart']} thùng {sp['minimart']['display_name']}")
    print(f"Bước 7    {bg_vuot['name']} {kh['vuot']['name']}: {THUNG['vuot']} thùng {sp['vuot']['display_name']}")
    print(f"Bước 8    {sp['fefo']['display_name']} ở {lo[0]['o']}: " + "; ".join(
        f"{l['name']} hạn {dt_odoo(l['han']) + dt.timedelta(hours=7):%d/%m/%Y} còn {p:.1f}% lúc giao, "
        f"{l['sl'] / sp['fefo']['n']:g} thùng" for l, p in zip(lo, pct)))
    print(f"          {bg_th['name']} {kh['tap_hoa']['name']} (30%), {bg_ks['name']} {kh['khach_san']['name']} (60%)")
    print(f"Bước 11   {bg_th['name']}: {THUNG['thieu']} thùng {sp['thieu']['display_name']}, tồn đạt hạn "
          f"{co_thung:g} thùng")
    return kb


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--src", default=DB_CHINH, help="database nguồn, chỉ đọc")
    p.add_argument("--db", default=DB_DEMO)
    p.add_argument("--clean", default=DB_CLEAN, help="bản sạch để reset")
    p.add_argument("--force", action="store_true", help="xóa --db và --clean nếu đã có rồi tạo lại")
    p.add_argument("--dir", type=Path, default=SEED, help="bộ seed của database nguồn (mặc định seed/demo)")
    p.add_argument("--ngay-giao", type=dt.date.fromisoformat, metavar="YYYY-MM-DD",
                   help="ngày giao của đơn trong ngày (mặc định ngày mai)")
    args = p.parse_args()
    hom_nay = dt.date.today()
    ngay_giao = args.ngay_giao or ngay_mai(hom_nay)
    kiem(ngay_giao > hom_nay, f"--ngay-giao {ngay_giao} phải sau hôm nay")
    kiem(args.db != args.clean and not {args.db, args.clean} & (DB_CAM | {args.src}),
         f"--db, --clean phải khác nhau và khác {sorted(DB_CAM | {args.src})}")

    url = args.url.rstrip("/")
    ql = QuanLyDb(url)
    co = [d for d in (args.db, args.clean) if ql.co(d)]
    if co and not args.force:
        sys.exit(f"Database {', '.join(co)} đã có. Thêm --force để xóa và tạo lại")
    if not os.environ.get("ODOO_PASSWORD"):
        os.environ["ODOO_PASSWORD"] = getpass.getpass("Mật khẩu Odoo của admin: ")
    mat_khau = os.environ.get("DEMO_PASSWORD") or getpass.getpass("Mật khẩu chung cho các tài khoản demo: ")
    kiem(len(mat_khau) >= 10, "DEMO_PASSWORD cần ít nhất 10 ký tự")

    nguon = ket_noi(url, args.src)
    thieu = [m["name"] for m in nguon.search_read(
        "ir.module.module", [("name", "in", ["pl_fefo_pick", "pl_delivery_route", "pl_purchase_replenish",
                                             "pl_credit_hold", "pl_scan_mobile", "stock_barcodes"])],
        ["name", "state"]) if m["state"] != "installed"]
    kiem(not thieu, f"{args.src} chưa cài: {thieu}")

    for d in co:
        ql.xoa(d)
        print(f"Đã xóa {d}")
    ql.nhan_ban(args.src, args.db)
    print(f"Đã nhân bản {args.src} thành {args.db}")
    nap_kich_ban(ket_noi(url, args.db), hom_nay, ngay_giao, mat_khau, args.dir)
    ql.nhan_ban(args.db, args.clean)
    print(f"\nĐã lưu {args.db} thành {args.clean}. Trước mỗi lần demo: python scripts/reset_demo_db.py")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        sys.exit(f"FAIL: {e}")
    except xmlrpc.client.Fault as e:
        dong = [d for d in e.faultString.strip().splitlines() if d.strip()]
        sys.exit(f"Lỗi từ Odoo: {dong[-1] if dong else e.faultString}")
    except (ConnectionError, OSError) as e:
        sys.exit(f"Không kết nối được Odoo: {e}. Kiểm tra docker compose ps và --url")
