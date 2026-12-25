"""Unit test so ô đã quét với ô gợi ý khi nhận hàng, không cần Odoo:

    python3 -m unittest discover -s custom_addons/pl_scan_mobile/tests -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "services"))

from o_goi_y import khac_goi_y, ten_cac_o  # noqa: E402

GOI_Y = [(1, 10, "A-03-2"), (2, 20, "A-05-1"), (3, 10, "A-03-2")]


class TestOGoiY(unittest.TestCase):
    def test_ten_khong_lap(self):
        self.assertEqual(ten_cac_o(GOI_Y), "A-03-2, A-05-1")
        self.assertEqual(ten_cac_o([]), "")

    def test_chua_quet_san_pham(self):
        self.assertEqual(khac_goi_y(20, "A-05-1", None, GOI_Y), "")
        self.assertEqual(khac_goi_y(30, "B-01-1", None, GOI_Y), "Ô B-01-1 khác ô gợi ý A-03-2, A-05-1")

    def test_da_quet_san_pham_chi_so_o_cua_san_pham(self):
        self.assertEqual(khac_goi_y(10, "A-03-2", 1, GOI_Y), "")
        self.assertEqual(khac_goi_y(20, "A-05-1", 1, GOI_Y), "Ô A-05-1 khác ô gợi ý A-03-2")

    def test_khong_co_goi_y_thi_khong_bao(self):
        self.assertEqual(khac_goi_y(None, "", None, GOI_Y), "")
        self.assertEqual(khac_goi_y(30, "B-01-1", None, []), "")
        self.assertEqual(khac_goi_y(30, "B-01-1", 9, GOI_Y), "")


if __name__ == "__main__":
    unittest.main()
