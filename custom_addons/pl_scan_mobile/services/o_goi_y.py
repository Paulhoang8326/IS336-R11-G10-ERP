"""So ô kệ vừa quét với ô gợi ý khi nhận hàng. Python thuần, không phụ thuộc Odoo.

goi_y: các dòng còn phải nhận, [(id sản phẩm, id ô, tên ô)], đã bỏ dòng không có ô gợi ý.
"""


def ten_cac_o(goi_y):
    """Tên các ô gợi ý, không lặp, theo thứ tự dòng trên phiếu."""
    return ", ".join(dict.fromkeys(ten for _, _, ten in goi_y))


def khac_goi_y(o_id, o_ten, sp_id, goi_y):
    """Câu báo khi ô đã quét khác ô gợi ý, không khác thì "".

    Chưa quét sản phẩm: so với ô của mọi dòng còn phải nhận. Đã quét: chỉ so với ô của sản phẩm đó.
    """
    if sp_id:
        goi_y = [g for g in goi_y if g[0] == sp_id]
    if not o_id or not goi_y or o_id in [g[1] for g in goi_y]:
        return ""
    return f"Ô {o_ten} khác ô gợi ý {ten_cac_o(goi_y)}"
