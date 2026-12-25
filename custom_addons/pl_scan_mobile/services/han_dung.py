"""Kiểm hạn dùng khi nhận hàng. Python thuần, không phụ thuộc Odoo."""

import datetime as dt

MUC_NHAN_PCT = 70  # quy định của kho: chỉ nhận lô còn từ 70% hạn dùng
MUC_TREN_PCT = 101  # dài hơn hạn dùng của sản phẩm: thường là gõ nhầm năm


def doc_ngay(chuoi):
    """'YYYY-MM-DD' (ô chọn ngày của trình duyệt) > date; sai thì None."""
    try:
        return dt.date.fromisoformat((chuoi or "").strip())
    except ValueError:
        return None


def con_lai_pct(han, hom_nay, tong_ngay):
    """% hạn dùng còn lại tại hom_nay, tổng hạn dùng lấy theo sản phẩm. Sản phẩm không khai tổng hạn thì None."""
    if not tong_ngay or tong_ngay <= 0:
        return None
    return (han - hom_nay).days / tong_ngay * 100


def xet(han, hom_nay, tong_ngay, muc=MUC_NHAN_PCT):
    """'het_han' (không nhận), 'thap' hoặc 'dai' (phải xác nhận lại), 'dat'."""
    if han <= hom_nay:
        return "het_han"
    pct = con_lai_pct(han, hom_nay, tong_ngay)
    if pct is None:
        return "dat"
    if pct < muc:
        return "thap"
    return "dai" if pct > MUC_TREN_PCT else "dat"
