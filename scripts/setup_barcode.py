#!/usr/bin/env python3
"""Cấu hình quét mã vạch (OCA stock_barcodes) theo luồng kho của nhóm. Chạy lại không đổi gì thêm.

1. Gán Barcode option group cho Receipts, Delivery Orders, Internal Transfers của kho (docs/barcode.md).
2. Sửa các nhóm tùy chọn quét để quét theo thứ tự vị trí → sản phẩm → lô:
   - Picking IN (nhập): quét ô kệ đích → sản phẩm → số lô (lô có rồi hoặc lô mới) → nhập số lượng, Confirm.
   - Picking OUT (xuất, có hướng dẫn theo dòng đã giữ FEFO): quét ô nguồn → sản phẩm → lô. Số lượng lấy sẵn từ
     dòng đang làm. Quét ô, sản phẩm hay lô khác dòng đang làm thì báo Wrong location / Wrong product / Wrong lot
     và không ghi gì.
   - Inventory (kiểm kê): quét ô kệ → sản phẩm → lô → nhập số đếm, Confirm (đếm lại thì thay số cũ); ô giữ
     nguyên để đếm tiếp; Apply ghi chênh lệch.
   Bộ tùy chọn mặc định của module không cho quét ô kệ khi nhập và kiểm kê, không cho quét sản phẩm, lô khi
   xuất, không tạo lô mới khi nhập và không chặn lô sai (docs/barcode_check.md, mục 3b).
3. Khi đã cài pl_scan_mobile: tạo tài khoản dùng chung của máy quét (may_quet_kho, nhóm "Máy quét kho"), đăng nhập
   xong vào thẳng trang quét /scan (docs/barcode.md, mục "Trang quét trên điện thoại").

    python scripts/setup_barcode.py --db pl_moc

Mật khẩu admin lấy từ ODOO_PASSWORD, không có thì hỏi. Mật khẩu tài khoản máy quét lấy từ MAY_QUET_PASSWORD; không
đặt thì tài khoản tạo ra chưa đăng nhập được, đặt biến rồi chạy lại (hoặc đặt mật khẩu trên Odoo).
"""

import argparse
import os
import sys
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

from chung import URL, ket_noi  # noqa: E402

M = "stock_barcodes"
# Trường loại thao tác của kho > nhóm tùy chọn quét.
NHOM_THEO_LOAI = {
    "in_type_id": f"{M}.stock_barcodes_option_group_picking_in",
    "out_type_id": f"{M}.stock_barcodes_option_group_picking_out",
    "int_type_id": f"{M}.stock_barcodes_option_group_picking_internal",
}


def tuy_chon(step, to_scan, required, forced=False, filled_default=False, clean_after_done=True):
    return dict(step=step, to_scan=to_scan, required=required, forced=forced, filled_default=filled_default,
                clean_after_done=clean_after_done)


# xmlid nhóm > (giá trị của nhóm, {field_name: giá trị tùy chọn}). Tùy chọn chưa có thì tạo, kèm "name".
CAU_HINH = {
    f"{M}.stock_barcodes_option_group_picking_in": (
        # auto_put_in_pack: mặc định bật, mỗi phiếu nhập quét xong bị đóng vào một kiện PACK... Tồn kho của nhóm
        # không dùng kiện (nhập không qua máy quét cũng không), nên tắt để tồn nằm rời như mọi lô khác.
        dict(barcode_guided_mode=False, create_lot=True, is_manual_qty=True, is_manual_confirm=True,
             fill_fields_from_lot=False, auto_put_in_pack=False),
        {
            "location_dest_id": tuy_chon(1, True, True),
            "product_id": tuy_chon(2, True, True),
            "lot_id": tuy_chon(3, True, True),
            # Số lô chưa có trong Odoo: nhận làm lô mới, tạo khi Confirm.
            "lot_name": dict(tuy_chon(3, True, False), name="Lot name", sequence=35),
            "product_qty": tuy_chon(4, False, True),
        },
    ),
    f"{M}.stock_barcodes_option_group_picking_out": (
        # Việc cần làm lấy theo dòng chi tiết (move line) để có lô FEFO đã giữ; theo move thì không có lô để so.
        dict(barcode_guided_mode="guided", source_pending_moves="move_line_ids", is_manual_qty=False,
             is_manual_confirm=False, fill_fields_from_lot=True, auto_lot=False),
        {
            "package_id": tuy_chon(1, False, False),
            "location_id": tuy_chon(1, True, True, forced=True),
            "product_id": tuy_chon(2, True, True, forced=True),
            "lot_id": tuy_chon(3, True, True, forced=True),
            "product_qty": tuy_chon(4, False, True, filled_default=True),
        },
    ),
    f"{M}.stock_barcodes_option_group_inventory": (
        # display_read_quant: danh sách và nút Apply lấy các quant đã đếm; tắt thì Apply không có quant nào.
        # no_increase_qty_done: quét lại cùng ô, lô thì số đếm mới thay số cũ, không cộng dồn.
        dict(is_manual_qty=True, is_manual_confirm=True, display_read_quant=True, no_increase_qty_done=True),
        {
            "location_id": tuy_chon(1, True, True, clean_after_done=False),
            "packaging_id": tuy_chon(2, True, False),
            "product_id": tuy_chon(2, True, True),
            "lot_id": tuy_chon(3, True, True),
            "product_qty": tuy_chon(4, False, True),
        },
    ),
}


def res_id(od, xmlid):
    module, ten = xmlid.split(".")
    r = od.search_read("ir.model.data", [("module", "=", module), ("name", "=", ten)], ["res_id"])
    if not r:
        sys.exit(f"Không có {xmlid}: chưa cài {M}")
    return r[0]["res_id"]


def khac(cu, moi):
    """Các khóa của `moi` có giá trị khác `cu` (many2one đọc ra [id, tên])."""
    return {k: v for k, v in moi.items() if (cu.get(k)[0] if isinstance(cu.get(k), list) else cu.get(k)) != v}


def gan_nhom(od):
    kho = od.search_read("stock.warehouse", [], list(NHOM_THEO_LOAI), order="id")
    if len(kho) != 1:
        sys.exit(f"Cần đúng 1 kho, đang có {len(kho)}")
    doi = 0
    for truong, xmlid in NHOM_THEO_LOAI.items():
        loai_id = kho[0][truong][0]
        loai = od("stock.picking.type", "read", [loai_id], fields=["name", "barcode_option_group_id"])[0]
        sua = khac(loai, {"barcode_option_group_id": res_id(od, xmlid)})
        if sua:
            od("stock.picking.type", "write", [loai_id], sua)
            doi += 1
        sau = od("stock.picking.type", "read", [loai_id], fields=["barcode_option_group_id"])[0]
        print(f"  {loai['name']}: {sau['barcode_option_group_id'][1]}")
    return doi


def sua_tuy_chon(od):
    tao = sua = 0
    for xmlid, (gia_tri_nhom, cac_tuy_chon) in CAU_HINH.items():
        nhom_id = res_id(od, xmlid)
        nhom = od("stock.barcodes.option.group", "read", [nhom_id], fields=["name", *gia_tri_nhom])[0]
        doi = khac(nhom, gia_tri_nhom)
        if doi:
            od("stock.barcodes.option.group", "write", [nhom_id], doi)
            sua += 1
        co = {o["field_name"]: o for o in od.search_read(
            "stock.barcodes.option", [("option_group_id", "=", nhom_id)],
            ["field_name", "step", "to_scan", "required", "forced", "filled_default", "clean_after_done"])}
        for truong, gia_tri in cac_tuy_chon.items():
            if truong not in co:
                od("stock.barcodes.option", "create", dict(gia_tri, field_name=truong, option_group_id=nhom_id))
                tao += 1
                continue
            doi = khac(co[truong], {k: v for k, v in gia_tri.items() if k not in ("name", "sequence")})
            if doi:
                od("stock.barcodes.option", "write", [co[truong]["id"]], doi)
                sua += 1
        thu_tu = od.search_read("stock.barcodes.option", [("option_group_id", "=", nhom_id), ("to_scan", "=", True)],
                                ["field_name", "step"], order="step, sequence, id")
        print(f"  {nhom['name']}: quét " + " → ".join(f"{o['step']}.{o['field_name']}" for o in thu_tu))
    return tao, sua


MAY_QUET = "may_quet_kho"
# Hoàn tất phiếu có phiếu bổ sung thì Odoo ghi tin nhắn vào phiếu, người ghi cần có email. Cùng tên miền với admin.
EMAIL_MAY_QUET = "may_quet_kho@example.com"


def tai_khoan_may_quet(od, url, db):
    """Tài khoản dùng chung của máy quét: chỉ nhóm "Máy quét kho" (kéo theo quyền kho mức người dùng)."""
    if not od.search_read("ir.module.module", [("name", "=", "pl_scan_mobile"), ("state", "=", "installed")], ["id"]):
        return "chưa cài pl_scan_mobile, bỏ qua"
    nhom = [res_id(od, "base.group_user"), res_id(od, "pl_scan_mobile.group_may_quet")]
    mk = os.environ.get("MAY_QUET_PASSWORD")
    co = od.search_read("res.users", [("login", "=", MAY_QUET), ("active", "in", [True, False])],
                        ["active", "groups_id", "email"])
    if not co:
        gia_tri = {"name": "Máy quét kho", "login": MAY_QUET, "email": EMAIL_MAY_QUET, "groups_id": [(6, 0, nhom)]}
        if mk:
            gia_tri["password"] = mk
        od("res.users", "create", gia_tri)
        viec = "tạo mới"
    else:
        sua = {}
        if not co[0]["active"]:
            sua["active"] = True
        if not co[0]["email"]:
            sua["email"] = EMAIL_MAY_QUET
        if not set(nhom) <= set(co[0]["groups_id"]):
            sua["groups_id"] = [(4, g) for g in nhom]
        # Mật khẩu chỉ ghi khi đăng nhập bằng mật khẩu đang đặt không được: chạy lại không đổi gì.
        if mk and not xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/common").authenticate(db, MAY_QUET, mk, {}):
            sua["password"] = mk
        if sua:
            od("res.users", "write", [co[0]["id"]], sua)
        viec = ("sửa " + ", ".join(sorted(sua))) if sua else "không đổi"
    return f"{MAY_QUET}: {viec}" + ("" if mk else "; chưa có MAY_QUET_PASSWORD nên chưa đặt mật khẩu")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--db", required=True)
    args = p.parse_args()
    od = ket_noi(args.url.rstrip("/"), args.db)
    print("Nhóm tùy chọn của loại thao tác")
    gan = gan_nhom(od)
    print("Tùy chọn quét")
    tao, sua = sua_tuy_chon(od)
    print(f"Gán nhóm: {gan}; tùy chọn tạo mới: {tao}, sửa: {sua}")
    print(f"Tài khoản máy quét: {tai_khoan_may_quet(od, args.url.rstrip('/'), args.db)}")


if __name__ == "__main__":
    main()
