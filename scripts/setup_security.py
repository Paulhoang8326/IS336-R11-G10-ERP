#!/usr/bin/env python3
"""Cấu hình bảo mật: độ dài mật khẩu tối thiểu và nhật ký thay đổi (docs/phan_quyen.md, mục "Bảo mật").

1. Mật khẩu tối thiểu 10 ký tự: tham số auth_password_policy.minlength của module auth_password_policy
   (Settings > General Settings > Permissions > Minimum Password Length). Áp dụng mỗi khi đặt hoặc đổi mật
   khẩu, kể cả qua script; mật khẩu đã đặt từ trước không bị kiểm lại.
2. Nhật ký (OCA auditlog), mỗi model một rule ở trạng thái Subscribed, ghi tạo, sửa, xóa; không ghi đọc và
   xuất file. Kiểu "Fast log": chỉ ghi giá trị được gửi lên khi tạo, sửa, không so toàn bộ bản ghi trước/sau,
   để không làm chậm xác nhận đơn và nhập kho. Xem ở Settings > Technical > Audit > Logs, hoặc nút
   Action > View logs trên từng bản ghi.

Chạy lại không đổi gì nếu đã đúng. Chưa cài auditlog hoặc auth_password_policy thì script cài.

    python scripts/setup_security.py --db pl_moc

Mật khẩu admin như scripts/seminar3: ODOO_PASSWORD, không có thì hỏi.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

from chung import URL, cai_module, ket_noi  # noqa: E402

MODULE = ["auth_password_policy", "auditlog"]
THAM_SO_MK = "auth_password_policy.minlength"
MK_TOI_THIEU = 10

# model -> tên rule. Thứ tự là thứ tự in ra.
NHAT_KY = {
    "sale.order": "Đơn bán",
    "purchase.order": "Đơn mua",
    "account.move": "Hóa đơn, bút toán",
    "stock.lot": "Lô hàng",
    "product.template": "Sản phẩm",
    "res.partner": "Khách hàng, nhà cung cấp",
}
CO_GHI = {"log_create": True, "log_write": True, "log_unlink": True, "log_read": False,
          "log_export_data": False, "log_type": "fast"}


def do_dai_mat_khau(od):
    hien = od("ir.config_parameter", "get_param", THAM_SO_MK) or "0"
    if int(hien) >= MK_TOI_THIEU:
        return f"{hien} ký tự, không đổi"
    od("ir.config_parameter", "set_param", THAM_SO_MK, str(MK_TOI_THIEU))
    return f"{hien} -> {MK_TOI_THIEU} ký tự"


def rule_nhat_ky(od, model, ten):
    m = od.search_read("ir.model", [("model", "=", model)], ["id"])
    if not m:
        sys.exit(f"Không có model {model}: thiếu module")
    co = od.search_read("auditlog.rule", [("model_id", "=", m[0]["id"])], ["state", "name", *CO_GHI])
    if not co:
        rid = od("auditlog.rule", "create", {"name": ten, "model_id": m[0]["id"], **CO_GHI})
        od("auditlog.rule", "subscribe", [rid])
        return "tạo mới"
    r = co[0]
    sua = {k: v for k, v in CO_GHI.items() if r[k] != v}
    if sua:
        # Rule đang Subscribed phải gỡ ra trước khi sửa, để auditlog gắn lại hàm ghi theo cấu hình mới.
        if r["state"] == "subscribed":
            od("auditlog.rule", "unsubscribe", [r["id"]])
        od("auditlog.rule", "write", [r["id"]], sua)
        r["state"] = "draft"
    if r["state"] != "subscribed":
        od("auditlog.rule", "subscribe", [r["id"]])
        sua["state"] = "subscribed"
    return ("sửa " + ", ".join(sorted(sua))) if sua else "không đổi"


def kiem_tra(od):
    """Danh sách lỗi cấu hình (rỗng là đúng). Dùng cho bước 5 của rebuild_main_db.py."""
    loi = []
    mk = int(od("ir.config_parameter", "get_param", THAM_SO_MK) or 0)
    if mk < MK_TOI_THIEU:
        loi.append(f"mật khẩu tối thiểu {mk} < {MK_TOI_THIEU}")
    rule = {r["model_model"]: r for r in od.search_read("auditlog.rule", [], ["model_model", "state", *CO_GHI])}
    for m in NHAT_KY:
        r = rule.get(m)
        if not r:
            loi.append(f"thiếu rule nhật ký {m}")
        elif r["state"] != "subscribed" or not all(r[k] for k in ("log_create", "log_write", "log_unlink")):
            loi.append(f"rule nhật ký {m} chưa Subscribed hoặc thiếu tạo/sửa/xóa")
    return loi


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=URL)
    p.add_argument("--db", required=True)
    args = p.parse_args()
    od = ket_noi(args.url.rstrip("/"), args.db)
    vua_cai = cai_module(od, *MODULE)
    if vua_cai:
        print(f"Đã cài: {', '.join(vua_cai)}")
    print(f"Mật khẩu tối thiểu: {do_dai_mat_khau(od)}")
    for model, ten in NHAT_KY.items():
        print(f"Nhật ký {model}: {rule_nhat_ky(od, model, ten)}")
    loi = kiem_tra(od)
    if loi:
        sys.exit("Cấu hình bảo mật chưa đúng: " + "; ".join(loi))


if __name__ == "__main__":
    main()
