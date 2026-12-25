"""Unit test kiểm hạn dùng khi nhận hàng, không cần Odoo:

    python3 -m unittest discover -s custom_addons/pl_scan_mobile/tests -v
"""

import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "services"))

import han_dung as h  # noqa: E402

HOM_NAY = dt.date(2026, 12, 25)


def sau(ngay):
    return HOM_NAY + dt.timedelta(days=ngay)


class TestHanDung(unittest.TestCase):
    def test_doc_ngay(self):
        self.assertEqual(h.doc_ngay("2027-06-30"), dt.date(2027, 6, 30))
        for sai in ("", None, "30/06/2027", "2027-02-30", "abc"):
            self.assertIsNone(h.doc_ngay(sai), sai)

    def test_dung_70_phan_tram_la_dat(self):
        self.assertEqual(h.xet(sau(70), HOM_NAY, 100), "dat")
        self.assertEqual(h.xet(sau(69), HOM_NAY, 100), "thap")

    def test_het_han_ke_ca_hom_nay(self):
        self.assertEqual(h.xet(HOM_NAY, HOM_NAY, 100), "het_han")
        self.assertEqual(h.xet(sau(-1), HOM_NAY, 100), "het_han")
        self.assertEqual(h.xet(sau(-1), HOM_NAY, 0), "het_han")

    def test_go_nham_nam(self):
        self.assertEqual(h.xet(sau(100), HOM_NAY, 100), "dat")
        self.assertEqual(h.xet(sau(465), HOM_NAY, 100), "dai")

    def test_san_pham_khong_khai_tong_han(self):
        self.assertIsNone(h.con_lai_pct(sau(5), HOM_NAY, 0))
        self.assertEqual(h.xet(sau(5), HOM_NAY, 0), "dat")


if __name__ == "__main__":
    unittest.main()
