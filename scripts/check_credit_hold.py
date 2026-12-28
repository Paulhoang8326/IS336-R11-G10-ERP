#!/usr/bin/env python3
"""Kiểm tra luồng giữ đơn chờ duyệt công nợ (pl_credit_hold) trên bản nhân bản của pl_moc.

Nhân bản pl_moc thành pl_credit_hold_check, cài pl_credit_hold (nếu chưa cài), đảm bảo có hai tài khoản
nv_kinh_doanh (group_sale_salesman, không phải manager) và ql_ban_hang (group_sale_manager) với mật khẩu
tạm trên bản nhân bản rồi chạy lần lượt 9 case qua XML-RPC đúng vai trò:

1. NVKD xác nhận đơn của khách trong hạn mức, không nợ quá hạn -> sale, pl_credit_state = none.
2. NVKD xác nhận đơn làm vượt hạn mức -> vẫn draft/sent, pl_credit_state = pending, có activity cho quản lý,
   có lý do, trả về display_notification.
3. Quản lý bấm Duyệt -> đơn sale, approved, activity đã đóng; giao hàng/FEFO vẫn chạy như check_o2c.
4. Khách có hóa đơn quá hạn (invoice_date_due < hôm nay) nhưng chưa vượt hạn mức -> NVKD xác nhận ra
   pending với lý do nợ quá hạn và activity cho quản lý.
5. Quản lý bấm Từ chối -> cancel, rejected, activity đã đóng, không có phiếu xuất.
6. Quản lý tự xác nhận đơn vượt hạn mức -> sale ngay, có ghi chú chatter.
7. NVKD xác nhận nhiều đơn một lần (1 dính, 1 không) -> chỉ đơn dính bị giữ, đơn còn lại sale.
8. NVKD xác nhận lần lượt 3 đơn của cùng một khách chưa có nợ, mỗi đơn khoảng 40% hạn mức: 2 đơn đầu sale (chưa
   xuất hóa đơn), đơn thứ 3 làm tổng vượt hạn mức nên bị giữ; lý do nêu riêng phần đơn đã xác nhận chưa xuất hóa
   đơn đúng bằng tổng 2 đơn đầu (công nợ dự kiến = credit + credit_to_invoice + đơn hiện tại).
9. Đơn đặt nhiều hơn hàng giao được (pl_fefo_pick): đủ hàng thì không hỏi; thiếu do hạn dùng, thiếu một phần (hai dòng
   cùng mã, một dòng theo tá), hết sạch thì báo giá nêu đúng số đặt, giao được, thiếu, khớp số Odoo giữ khi xác nhận.
   Nút Confirm hỏi lại, chọn tiếp thì sale; action_confirm qua API vẫn sale ngay; lịch sử đơn ghi phần thiếu. Đơn bị
   giữ công nợ thì chưa ghi; Quản lý bấm Approve Credit cũng được hỏi trước khi duyệt.

Xong thì xóa bản nhân bản trừ khi dùng --keep. Sai điều nào thì in FAIL, mã thoát khác 0.

    python scripts/check_credit_hold.py
    python scripts/check_credit_hold.py --keep
"""

import argparse
import datetime as dt
import getpass
import os
import re
import secrets
import sys
import xmlrpc.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "seminar3"))

import check_o2c  # noqa: E402
from chung import DB_CHINH, URL, Odoo, QuanLyDb, cai_module, goi, ket_noi, kiem, utc  # noqa: E402
from seed_import import GIO_DAT_HANG, doc_csv  # noqa: E402
from setup_purchase import nhom_mong_doi, res_id  # noqa: E402
from setup_sales import NV_KINH_DOANH, QL_BAN_HANG, TAI_KHOAN, tai_khoan  # noqa: E402

DB_CHECK = "pl_credit_hold_check"
SEED = ROOT / "seed" / "demo"
NCC = "NCC01"


class Bang(check_o2c.Bang):
    BUOC = [
        "Cài pl_credit_hold, vai trò NVKD và Quản lý",
        "1. NVKD xác nhận đơn trong hạn mức, không quá hạn",
        "2. NVKD xác nhận đơn vượt hạn mức",
        "3. Quản lý bấm Duyệt + kiểm tra giao hàng/FEFO",
        "4. Khách có hóa đơn quá hạn (chưa vượt hạn mức)",
        "5. Quản lý bấm Từ chối",
        "6. Quản lý tự xác nhận đơn vượt hạn mức",
        "7. Confirm nhiều đơn một lần (1 dính, 1 không)",
        "8. Nhiều đơn liên tiếp, tổng vượt hạn mức",
        "9. Đơn đặt nhiều hơn hàng giao được",
    ]


class CreditHoldCheck:
    def __init__(self, od, url, db, ngay_moc):
        self.od, self.url, self.db, self.ngay_moc = od, url, db, ngay_moc
        self.giao = check_o2c.dt_odoo(utc(ngay_moc, GIO_DAT_HANG))
        self.nv = self.ql = None
        self.kho_id = None
        self.sp = None
        self.kh = {}
        self.don = {}
        self.manager_ids = set()

    def buoc_0(self):
        od = self.od
        vua_cai = cai_module(od, "pl_credit_hold")
        print(f"Đã cài trên {self.db}: {', '.join(vua_cai) if vua_cai else '(đã cài sẵn)'}")

        # Kiểm tra company đang bật account_use_credit_limit.
        ct = od("res.users", "read", [od.uid], fields=["company_id"])[0]["company_id"][0]
        ct_info = od("res.company", "read", [ct], fields=["account_use_credit_limit"])[0]
        kiem(ct_info["account_use_credit_limit"], "company chưa bật account_use_credit_limit")

        # Đảm bảo hai tài khoản bán hàng tồn tại trên bản nhân bản và đặt mật khẩu ngẫu nhiên.
        ql_gid = res_id(od, "sales_team.group_sale_manager")
        mk = {}
        for login, (_, _, xmlids, _) in TAI_KHOAN.items():
            tai_khoan(od, self.url, self.db, login)
            u = od.search_read("res.users", [("login", "=", login), ("active", "=", True)], ["groups_id"])
            kiem(u, f"không tạo/đọc được tài khoản {login}")
            kiem(set(u[0]["groups_id"]) == nhom_mong_doi(od, xmlids), f"{login} sai nhóm quyền")
            mk[login] = secrets.token_urlsafe(16)
            od("res.users", "write", [u[0]["id"]], {"password": mk[login]})
        nv_u = od.search_read("res.users", [("login", "=", NV_KINH_DOANH)], ["groups_id"])[0]
        kiem(ql_gid not in nv_u["groups_id"], f"{NV_KINH_DOANH} không được thuộc group_sale_manager")

        self.nv = Odoo(self.url, self.db, NV_KINH_DOANH, mk[NV_KINH_DOANH])
        self.ql = Odoo(self.url, self.db, QL_BAN_HANG, mk[QL_BAN_HANG])

        # Danh sách quản lý bán hàng đang hoạt động (nhận To-Do activity).
        grp = od("res.groups", "read", [ql_gid], fields=["users"])[0]["users"]
        mgrs = od.search_read("res.users", [("id", "in", grp), ("active", "=", True), ("share", "=", False)], ["login"])
        self.manager_ids = {m["id"] for m in mgrs}
        kiem(self.ql.uid in self.manager_ids, f"{QL_BAN_HANG} không nằm trong danh sách quản lý nhận activity")

        # Kho và sản phẩm có tồn FEFO đủ (như check_o2c).
        kho = od.search_read("stock.warehouse", [("code", "=", "PL")], ["id"])
        kiem(kho, "không có kho PL")
        self.kho_id = kho[0]["id"]
        self.sp = self._chon_san_pham()

        # Chọn 6 khách khác nhau có hạn mức nợ từ seed (ưu tiên hạn mức nhỏ nhất để dễ kiểm tra).
        rows = sorted(
            [r for r in doc_csv(SEED / "khach_hang.csv") if r["han_muc_no"] and int(r["han_muc_no"]) > 0],
            key=lambda r: (int(r["han_muc_no"]), r["ma_kh"]),
        )
        kiem(len(rows) >= 6, f"chỉ có {len(rows)} khách có hạn mức trong seed, cần ít nhất 6")
        roles = ["sach", "vuot", "qua_han", "ql", "batch_vuot", "lien_tiep"]
        for vai, row in zip(roles, rows[:6]):
            kh = od.search_read(
                "res.partner",
                [("ref", "=", row["ma_kh"]), ("parent_id", "=", False)],
                ["ref", "name", "credit_limit", "use_partner_credit_limit", "credit", "pl_min_shelf_life_pct"],
            )
            kiem(kh, f"không có khách {row['ma_kh']}")
            kiem(kh[0]["credit_limit"] > 0, f"{row['ma_kh']} không có credit_limit > 0")
            self.kh[vai] = kh[0]

        print(f"Sản phẩm: {self.sp['display_name']} (thùng {self.sp['n']})")
        print(f"Quản lý nhận activity ({len(self.manager_ids)}): {', '.join(m['login'] for m in mgrs)}")
        return f"cài {', '.join(vua_cai) or 'sẵn'}; {NV_KINH_DOANH}, {QL_BAN_HANG} đúng nhóm"

    # ------------------------------------------------------------------ helpers

    def _chon_san_pham(self):
        od = self.od
        sps = od.search_read(
            "product.product",
            [("default_code", "=like", f"{NCC}-%"), ("name", "ilike", "dầu"), ("categ_id.name", "=", "Dầu ăn")],
            ["default_code", "display_name", "expiration_time", "uom_id"],
            order="default_code",
        )
        kiem(sps, f"không có mã dầu ăn {NCC}")
        tot = None
        for sp in sps:
            lo = od.search_read("stock.lot", [("product_id", "=", sp["id"]), ("product_qty", ">", 0)], ["expiration_date"])
            giua = sum(
                1
                for l in lo
                if l["expiration_date"]
                and 30 <= check_o2c.con_pct(check_o2c.dt_odoo(l["expiration_date"]), self.giao, sp["expiration_time"]) < 60
            )
            diem = (giua > 0, len(lo))
            if tot is None or diem > tot[0]:
                tot = (diem, sp)
        sp = tot[1]
        goi_thung = od.search_read("product.packaging", [("product_id", "=", sp["id"])], ["qty"])
        sp["n"] = int(goi_thung[0]["qty"]) if goi_thung else 1
        sp["thung_id"] = goi_thung[0]["id"] if goi_thung else False
        return sp

    def _tao_hoa_don(self, partner_id, so_tien, invoice_date, due_date, mo_ta="Công nợ kiểm tra"):
        od = self.od
        hd = od(
            "account.move",
            "create",
            {
                "move_type": "out_invoice",
                "partner_id": partner_id,
                "invoice_date": invoice_date.isoformat(),
                "invoice_date_due": due_date.isoformat(),
                "invoice_line_ids": [
                    (0, 0, {"name": mo_ta, "quantity": 1, "price_unit": so_tien, "tax_ids": [(6, 0, [])]})
                ],
            },
        )
        goi(od, "account.move", "action_post", [hd])
        # Đảm bảo ngày đến hạn sau post đúng như yêu cầu (tránh payment term ghi đè).
        od("account.move", "write", [hd], {"invoice_date_due": due_date.isoformat()})
        return od(
            "account.move",
            "read",
            [hd],
            fields=["name", "state", "payment_state", "invoice_date_due", "amount_residual"],
        )[0]

    def _tao_don(self, user_od, partner_id, so_thung=2):
        sp = self.sp
        so_id = user_od(
            "sale.order",
            "create",
            {
                "partner_id": partner_id,
                "warehouse_id": self.kho_id,
                "date_order": utc(self.ngay_moc, GIO_DAT_HANG),
                "commitment_date": utc(self.ngay_moc, GIO_DAT_HANG),
                "order_line": [
                    (
                        0,
                        0,
                        {
                            "product_id": sp["id"],
                            "product_uom_qty": so_thung * sp["n"],
                            "product_packaging_id": sp["thung_id"],
                        },
                    )
                ],
            },
        )
        return self._doc_don(so_id)

    def _doc_don(self, so_id):
        return self.od(
            "sale.order",
            "read",
            [so_id],
            fields=["name", "state", "amount_total", "pl_credit_state", "pl_credit_reason", "picking_ids", "partner_id"],
        )[0]

    def _activities(self, so_id):
        return self.od.search_read(
            "mail.activity",
            [("res_model", "=", "sale.order"), ("res_id", "=", so_id), ("pl_credit_hold", "=", True)],
            ["user_id", "summary", "activity_type_id"],
        )

    def _chatter(self, so_id):
        return self.od.search_read(
            "mail.message",
            [("model", "=", "sale.order"), ("res_id", "=", so_id)],
            ["body", "author_id", "message_type"],
            order="id desc",
        )

    # ------------------------------------------------------------------ các case

    def buoc_1(self):
        kh = self.kh["sach"]
        so = self._tao_don(self.nv, kh["id"], so_thung=1)
        kiem(so["amount_total"] < kh["credit_limit"], "đơn test lớn hơn hạn mức khách sạch")
        goi(self.nv, "sale.order", "action_confirm", [so["id"]])
        so = self._doc_don(so["id"])
        kiem(so["state"] == "sale", f"{so['name']} đang {so['state']}, cần sale")
        kiem(so["pl_credit_state"] == "none", f"{so['name']} pl_credit_state={so['pl_credit_state']}, cần none")
        kiem(not self._activities(so["id"]), f"{so['name']} không vi phạm nhưng lại có activity công nợ")
        print(f"  {so['name']} ({kh['ref']}): {so['amount_total']:,.0f} đ / hạn mức {kh['credit_limit']:,.0f} đ -> sale, none")
        return f"{so['name']}: sale, pl_credit_state=none"

    def buoc_2(self):
        kh = self.kh["vuot"]
        so = self._tao_don(self.nv, kh["id"], so_thung=2)
        today = dt.date.today()
        # Hóa đơn chưa quá hạn (đến hạn sau 30 ngày), đẩy credit + đơn vượt hạn mức.
        no_cu = self._tao_hoa_don(
            kh["id"],
            round(kh["credit_limit"] - so["amount_total"] / 2),
            invoice_date=today,
            due_date=today + dt.timedelta(days=30),
            mo_ta="Công nợ chưa quá hạn (case 2)",
        )
        res = goi(self.nv, "sale.order", "action_confirm", [so["id"]])
        so = self._doc_don(so["id"])
        self.don["vuot"] = so
        kiem(so["state"] in ("draft", "sent"), f"{so['name']} bị xác nhận ({so['state']}), đáng lẽ phải giữ")
        kiem(so["pl_credit_state"] == "pending", f"{so['name']} pl_credit_state={so['pl_credit_state']}, cần pending")
        kiem(bool(so["pl_credit_reason"]), f"{so['name']} không có pl_credit_reason")
        kiem(not so["picking_ids"], f"{so['name']} đang chờ duyệt nhưng đã sinh phiếu xuất")
        kiem(isinstance(res, dict) and res.get("tag") == "display_notification", f"không trả display_notification: {res}")

        acts = self._activities(so["id"])
        act_uids = {a["user_id"][0] for a in acts}
        kiem(self.ql.uid in act_uids, f"thiếu To-Do activity cho {QL_BAN_HANG}: {acts}")
        kiem(self.manager_ids <= act_uids, f"chưa đủ activity cho mọi quản lý: có {act_uids}, cần {self.manager_ids}")

        # NVKD không được tự bấm Duyệt.
        bi_chan = False
        try:
            self.nv("sale.order", "action_pl_credit_approve", [so["id"]])
        except xmlrpc.client.Fault:
            bi_chan = True
        kiem(bi_chan, f"{NV_KINH_DOANH} tự gọi action_pl_credit_approve không bị chặn")

        print(f"  {so['name']} ({kh['ref']}): nợ {no_cu['name']} {no_cu['amount_residual']:,.0f} đ -> pending")
        print(f"  Lý do: {so['pl_credit_reason']}")
        return f"{so['name']}: {so['state']}, pending, {len(acts)} activity, có lý do"

    def buoc_3(self):
        so_id = self.don["vuot"]["id"]
        kh = self.kh["vuot"]
        goi(self.ql, "sale.order", "action_pl_credit_approve", [so_id])
        so = self._doc_don(so_id)
        kiem(so["state"] == "sale", f"{so['name']} đang {so['state']} sau khi Quản lý duyệt")
        kiem(so["pl_credit_state"] == "approved", f"{so['name']} pl_credit_state={so['pl_credit_state']}, cần approved")
        kiem(not self._activities(so_id), f"{so['name']} vẫn còn activity công nợ sau khi duyệt")

        # Kiểm tra giao hàng / FEFO hoạt động như check_o2c.
        phieu = self.od.search_read(
            "stock.picking",
            [("sale_id", "=", so_id), ("picking_type_code", "=", "outgoing")],
            ["name", "state", "scheduled_date"],
        )
        kiem(len(phieu) == 1, f"{so['name']}: có {len(phieu)} phiếu xuất")
        if phieu[0]["state"] != "assigned":
            goi(self.od, "stock.picking", "action_assign", [phieu[0]["id"]])
        p = self.od("stock.picking", "read", [phieu[0]["id"]], fields=["name", "state", "scheduled_date"])[0]
        kiem(p["state"] == "assigned", f"{p['name']} đang {p['state']}, cần assigned (Ready)")

        mls = self.od.search_read("stock.move.line", [("picking_id", "=", p["id"])], ["lot_id", "quantity"])
        kiem(sum(m["quantity"] for m in mls) == 2 * self.sp["n"], f"{p['name']} giữ sai số lượng: {mls}")
        lo = {
            l["id"]: l
            for l in self.od.search_read("stock.lot", [("product_id", "=", self.sp["id"])], ["name", "expiration_date"])
        }
        pct = kh["pl_min_shelf_life_pct"] or 0
        for m in mls:
            kiem(m["lot_id"], f"{p['name']} giữ dòng không có lô")
            l = lo[m["lot_id"][0]]
            con = check_o2c.con_pct(check_o2c.dt_odoo(l["expiration_date"]), self.giao, self.sp["expiration_time"])
            print(f"  {p['name']} giữ lô {l['name']} còn {con:.1f}% (yêu cầu >= {pct}%)")
            kiem(con >= pct, f"{p['name']} giữ lô {l['name']} còn {con:.1f}% < {pct}%")
        return f"{so['name']}: sale, approved, {p['name']} Ready, FEFO >= {pct}%"

    def buoc_4(self):
        kh = self.kh["qua_han"]
        today = dt.date.today()
        # Hóa đơn nhỏ (500k << hạn mức >= 30M) nhưng đã quá hạn 5 ngày.
        hd_qh = self._tao_hoa_don(
            kh["id"],
            500_000,
            invoice_date=today - dt.timedelta(days=15),
            due_date=today - dt.timedelta(days=5),
            mo_ta="Hóa đơn quá hạn (case 4)",
        )
        so = self._tao_don(self.nv, kh["id"], so_thung=1)
        kiem(500_000 + so["amount_total"] < kh["credit_limit"], "đơn case 4 vô tình vượt hạn mức")
        res = goi(self.nv, "sale.order", "action_confirm", [so["id"]])
        so = self._doc_don(so["id"])
        self.don["qua_han"] = so
        kiem(so["state"] in ("draft", "sent"), f"{so['name']} bị xác nhận ({so['state']}) dù có nợ quá hạn")
        kiem(so["pl_credit_state"] == "pending", f"{so['name']} pl_credit_state={so['pl_credit_state']}, cần pending")
        kiem(hd_qh["name"] in (so["pl_credit_reason"] or ""), f"lý do không nêu hóa đơn quá hạn {hd_qh['name']}: {so['pl_credit_reason']}")
        kiem(isinstance(res, dict) and res.get("tag") == "display_notification", f"không trả display_notification: {res}")
        acts = self._activities(so["id"])
        kiem(self.ql.uid in {a["user_id"][0] for a in acts}, f"thiếu activity cho {QL_BAN_HANG}")
        print(f"  {so['name']} ({kh['ref']}): hóa đơn quá hạn {hd_qh['name']} (hạn {hd_qh['invoice_date_due']}) -> pending")
        print(f"  Lý do: {so['pl_credit_reason']}")
        return f"{so['name']}: {so['state']}, pending, lý do quá hạn {hd_qh['name']}"

    def buoc_5(self):
        so_id = self.don["qua_han"]["id"]
        goi(self.ql, "sale.order", "action_pl_credit_reject", [so_id])
        so = self._doc_don(so_id)
        kiem(so["state"] == "cancel", f"{so['name']} đang {so['state']} sau khi Quản lý từ chối, cần cancel")
        kiem(so["pl_credit_state"] == "rejected", f"{so['name']} pl_credit_state={so['pl_credit_state']}, cần rejected")
        kiem(not self._activities(so_id), f"{so['name']} vẫn còn activity công nợ sau khi từ chối")
        kiem(not so["picking_ids"], f"{so['name']} bị từ chối nhưng vẫn có phiếu xuất")
        print(f"  {so['name']}: cancel, rejected, activity đã đóng")
        return f"{so['name']}: cancel, pl_credit_state=rejected"

    def buoc_6(self):
        kh = self.kh["ql"]
        so = self._tao_don(self.ql, kh["id"], so_thung=2)
        today = dt.date.today()
        self._tao_hoa_don(
            kh["id"],
            round(kh["credit_limit"] - so["amount_total"] / 2),
            invoice_date=today,
            due_date=today + dt.timedelta(days=30),
            mo_ta="Công nợ vượt hạn mức (case 6)",
        )
        msg_truoc = {m["id"] for m in self._chatter(so["id"])}
        goi(self.ql, "sale.order", "action_confirm", [so["id"]])
        so = self._doc_don(so["id"])
        kiem(so["state"] == "sale", f"{so['name']} đang {so['state']} sau khi Quản lý tự xác nhận")
        kiem(so["pl_credit_state"] == "none", f"{so['name']} pl_credit_state={so['pl_credit_state']}, cần none")
        msg_moi = [m for m in self._chatter(so["id"]) if m["id"] not in msg_truoc and m["body"]]
        co_chatter = any(
            ("credit" in m["body"].lower() or "công nợ" in m["body"].lower() or "hạn mức" in m["body"].lower())
            for m in msg_moi
        )
        kiem(co_chatter, f"{so['name']} không có ghi chú chatter khi Quản lý tự xác nhận đơn vượt hạn mức: {msg_moi}")
        print(f"  {so['name']} ({kh['ref']}): Quản lý tự xác nhận -> sale ngay, đã ghi chatter")
        return f"{so['name']}: sale ngay, có chatter"

    def buoc_7(self):
        kh_bad = self.kh["batch_vuot"]
        kh_ok = self.kh["sach"]
        so_bad = self._tao_don(self.nv, kh_bad["id"], so_thung=2)
        so_ok = self._tao_don(self.nv, kh_ok["id"], so_thung=1)
        today = dt.date.today()
        self._tao_hoa_don(
            kh_bad["id"],
            round(kh_bad["credit_limit"] - so_bad["amount_total"] / 2),
            invoice_date=today,
            due_date=today + dt.timedelta(days=30),
            mo_ta="Công nợ vượt hạn mức (case 7)",
        )
        res = goi(self.nv, "sale.order", "action_confirm", [so_bad["id"], so_ok["id"]])
        so_bad = self._doc_don(so_bad["id"])
        so_ok = self._doc_don(so_ok["id"])
        kiem(so_bad["state"] in ("draft", "sent"), f"{so_bad['name']} phải bị giữ, đang {so_bad['state']}")
        kiem(so_bad["pl_credit_state"] == "pending", f"{so_bad['name']} phải pending, đang {so_bad['pl_credit_state']}")
        kiem(so_ok["state"] == "sale", f"{so_ok['name']} phải sale, đang {so_ok['state']}")
        kiem(so_ok["pl_credit_state"] == "none", f"{so_ok['name']} phải none, đang {so_ok['pl_credit_state']}")
        kiem(isinstance(res, dict) and res.get("tag") == "display_notification", f"không trả display_notification: {res}")
        print(f"  Batch [{so_bad['name']}, {so_ok['name']}] -> {so_bad['name']} pending (giữ), {so_ok['name']} sale")
        return f"{so_bad['name']} pending, {so_ok['name']} sale"

    def buoc_8(self):
        kh = self.kh["lien_tiep"]
        kiem(not kh["credit"], f"{kh['ref']} đã có nợ {kh['credit']:,.0f} đ, cần khách chưa có nợ")
        # Đơn 1 thùng để biết giá một thùng của khách (bảng giá), rồi chọn số thùng để mỗi đơn ~40% hạn mức.
        thu = self._tao_don(self.nv, kh["id"], so_thung=1)
        self.od("sale.order", "unlink", [thu["id"]])
        so_thung = max(1, int(0.4 * kh["credit_limit"] // thu["amount_total"]))
        don = []
        for _ in range(3):
            so = self._tao_don(self.nv, kh["id"], so_thung=so_thung)
            kiem(so["amount_total"] < kh["credit_limit"], f"{so['name']} một mình đã vượt hạn mức")
            goi(self.nv, "sale.order", "action_confirm", [so["id"]])
            don.append(self._doc_don(so["id"]))
        tong2 = don[0]["amount_total"] + don[1]["amount_total"]
        kiem(tong2 <= kh["credit_limit"] < tong2 + don[2]["amount_total"],
             f"số liệu không đúng kịch bản: 2 đơn {tong2:,.0f}, 3 đơn {tong2 + don[2]['amount_total']:,.0f}, "
             f"hạn mức {kh['credit_limit']:,.0f}")
        for so in don[:2]:
            kiem(so["state"] == "sale" and so["pl_credit_state"] == "none",
                 f"{so['name']} {so['state']}/{so['pl_credit_state']}, cần sale/none")
        so3 = don[2]
        kiem(so3["state"] in ("draft", "sent") and so3["pl_credit_state"] == "pending",
             f"{so3['name']} làm vượt hạn mức nhưng {so3['state']}/{so3['pl_credit_state']}, cần giữ pending")
        chua_hd = self.od("res.partner", "read", [kh["id"]], fields=["credit_to_invoice", "credit"])[0]
        kiem(abs(chua_hd["credit_to_invoice"] - tong2) < 1,
             f"credit_to_invoice {chua_hd['credit_to_invoice']:,.0f} khác tổng 2 đơn {tong2:,.0f}")
        ly_do = so3["pl_credit_reason"] or ""
        kiem("chưa xuất hóa đơn" in ly_do or "not yet invoiced" in ly_do, f"lý do không tách phần chưa xuất hóa đơn: {ly_do}")
        so_tien = [f"{tong2:,.0f}".replace(",", c) for c in (",", ".")]
        kiem(any(x in ly_do for x in so_tien), f"lý do không nêu {tong2:,.0f} đ của 2 đơn chưa xuất hóa đơn: {ly_do}")
        print(f"  {kh['ref']} hạn mức {kh['credit_limit']:,.0f} đ, mỗi đơn {so_thung} thùng")
        for so in don:
            print(f"  {so['name']}: {so['amount_total']:,.0f} đ -> {so['state']}, {so['pl_credit_state']}")
        print(f"  Lý do: {ly_do}")
        return (f"{don[0]['name']}, {don[1]['name']} sale (chưa xuất hóa đơn {tong2:,.0f} đ); "
                f"{so3['name']} pending")

    # ------------------------------------------------------------------ case 9: thiếu hàng

    def _giao_duoc(self, sp, pct):
        """Tự tính từ stock.quant: tồn chưa bị giữ của các lô còn đủ `pct`% hạn dùng vào ngày giao."""
        han_min = self.giao + dt.timedelta(days=-(-pct * sp["expiration_time"] // 100))
        return sum(
            q["quantity"] - q["reserved_quantity"]
            for q in self.od.search_read(
                "stock.quant",
                [("product_id", "=", sp["id"]), ("location_id.usage", "=", "internal")],
                ["quantity", "reserved_quantity", "expiration_date"],
            )
            if not q["expiration_date"] or check_o2c.dt_odoo(q["expiration_date"]) >= han_min
        )

    def _khach_moi(self, pct):
        """Khách yêu cầu `pct`% hạn dùng, chưa có nợ; đặt hạn mức rất cao trên bản nhân bản để chỉ còn xét thiếu hàng."""
        da_dung = {k["ref"] for k in self.kh.values()}
        for r in doc_csv(SEED / "khach_hang.csv"):
            if int(r["han_dung_toi_thieu_pct"] or 0) != pct or r["ma_kh"] in da_dung:
                continue
            kh = self.od.search_read(
                "res.partner",
                [("ref", "=", r["ma_kh"]), ("parent_id", "=", False)],
                ["ref", "pl_min_shelf_life_pct", "credit"],
            )
            if kh and kh[0]["pl_min_shelf_life_pct"] == pct and not kh[0]["credit"]:
                self.od("res.partner", "write", [kh[0]["id"]], {"credit_limit": 1e12})
                return kh[0]
        raise AssertionError(f"không có khách {pct}% hạn dùng, chưa có nợ")

    def _don_thieu(self, partner_id, sp, *dong):
        """Báo giá của NVKD, mỗi dòng là (số lượng, đơn vị hoặc None)."""
        return self.nv("sale.order", "create", {
            "partner_id": partner_id,
            "warehouse_id": self.kho_id,
            "commitment_date": utc(self.ngay_moc, GIO_DAT_HANG),
            "order_line": [
                (0, 0, {"product_id": sp["id"], "product_uom_qty": sl, **({"product_uom": dv} if dv else {})})
                for sl, dv in dong
            ],
        })

    @staticmethod
    def _doc_bang_thieu(html):
        """Các dòng (đặt, giao được, thiếu) trong bảng thiếu hàng."""
        return [
            tuple(int(re.sub(r"\D", "", o)) for o in re.findall(r"<td[^>]*>([^<]*)</td>", dong)[1:])
            for dong in re.findall(r"<tr>(.*?)</tr>", html or "", re.S) if "<td" in dong
        ]

    def _canh_bao(self, user_od, so_id):
        return self._doc_bang_thieu(user_od("sale.order", "read", [so_id], fields=["pl_shortage_html"])[0]["pl_shortage_html"])

    def _ghi_thieu(self, so_id):
        """Các bảng thiếu hàng trong lịch sử đơn."""
        return [b for b in (self._doc_bang_thieu(m["body"]) for m in self._chatter(so_id)) if b]

    def _hop_hoi(self, res, so_id, trang_thai):
        kiem(isinstance(res, dict) and res.get("res_model") == "pl.sale.shortage.confirm", f"không hỏi lại: {res}")
        so = self._doc_don(so_id)
        kiem((so["state"], so["pl_credit_state"]) == ("draft", trang_thai) and not so["picking_ids"],
             f"{so['name']} đã đổi khi mới mở hộp hỏi: {so['state']}, {so['pl_credit_state']}")
        return res["res_id"], res["context"]

    def _kiem_don_thieu(self, so_id, mong, credit="none"):
        """Đơn đã xác nhận: Odoo giữ đúng số đã báo, lịch sử đơn có đúng một bảng đúng số."""
        so = self._doc_don(so_id)
        kiem((so["state"], so["pl_credit_state"]) == ("sale", credit),
             f"{so['name']} đang {so['state']}/{so['pl_credit_state']}, cần sale/{credit}")
        moves = self.od.search_read("stock.move", [("picking_id", "in", so["picking_ids"])], ["product_uom_qty", "quantity"])
        dat, giu = sum(m["product_uom_qty"] for m in moves), sum(m["quantity"] for m in moves)
        kiem((dat, giu) == mong[:2], f"{so['name']}: Odoo giữ {giu:g}/{dat:g}, cảnh báo nói {mong[1]}/{mong[0]}")
        kiem(self._ghi_thieu(so_id) == [[mong]], f"{so['name']}: lịch sử đơn ghi {self._ghi_thieu(so_id)}, cần một bảng {mong}")
        return so["name"]

    def buoc_9(self):
        od, nv = self.od, self.nv
        kh30, kh60 = self._khach_moi(30), self._khach_moi(60)
        ta = res_id(od, "uom.product_uom_dozen")
        for sp in od.search_read("product.product", [("default_code", "=like", "NCC%"), ("use_expiration_date", "=", True)],
                                 ["default_code", "expiration_time"], order="default_code"):
            a, b = int(self._giao_duoc(sp, 30)), int(self._giao_duoc(sp, 60))
            if b >= 1 and a >= b + 5 and a > 24:
                break
        else:
            raise AssertionError("không có mã nào vừa có lô đạt 60% vừa có lô chỉ đạt 30%")
        print(f"  {sp['default_code']}: khách 30% giao được {a}, khách 60% giao được {b}")

        def huy(so_id):
            od("sale.order", "action_cancel", [so_id], context={"disable_cancel_warning": True})

        # Đủ hàng: không cảnh báo, nút Confirm xác nhận luôn, lịch sử không ghi thiếu.
        so_id = self._don_thieu(kh60["id"], sp, (b, None))
        kiem(not self._canh_bao(nv, so_id), "đủ hàng mà vẫn cảnh báo")
        goi(nv, "sale.order", "action_pl_confirm", [so_id])
        kiem(self._doc_don(so_id)["state"] == "sale" and not self._ghi_thieu(so_id), "đơn đủ hàng không xác nhận thẳng")
        huy(so_id)

        # Thiếu do hạn dùng: tồn đủ cho khách 30% nhưng khách 60% chỉ giao được b. Bấm nút, bị hỏi, xác nhận tiếp.
        mong = (b + 5, b, 5)
        so_id = self._don_thieu(kh60["id"], sp, (b + 5, None))
        kiem(self._canh_bao(nv, so_id) == [mong], f"thiếu do hạn dùng: cảnh báo {self._canh_bao(nv, so_id)}, cần {mong}")
        w, ctx = self._hop_hoi(nv("sale.order", "action_pl_confirm", [so_id]), so_id, "none")
        goi(nv, "pl.sale.shortage.confirm", "action_confirm_anyway", [w], context=ctx)
        ten = [self._kiem_don_thieu(so_id, mong)]
        print(f"  {ten[-1]} thiếu do hạn dùng (đặt, giao được, thiếu) = {mong}: hỏi lại rồi sale")
        huy(so_id)

        # Thiếu một phần: hai dòng cùng mã, từng dòng thì đủ, cộng lại thì thiếu. Gọi API thì sale ngay.
        mong = (a + 5, a, 5)
        so_id = self._don_thieu(kh30["id"], sp, (1, ta), (a + 5 - 12, None))
        kiem(self._canh_bao(nv, so_id) == [mong], f"hai dòng cùng mã: cảnh báo {self._canh_bao(nv, so_id)}, cần {mong}")
        goi(nv, "sale.order", "action_confirm", [so_id])
        ten.append(self._kiem_don_thieu(so_id, mong))
        print(f"  {ten[-1]} hai dòng cùng mã, một dòng theo tá = {mong}: action_confirm qua API sale ngay")

        # Hết sạch: đơn trên đã giữ hết hàng.
        mong = (5, 0, 5)
        so_id = self._don_thieu(kh30["id"], sp, (5, None))
        kiem(self._canh_bao(nv, so_id) == [mong], f"hết hàng: cảnh báo {self._canh_bao(nv, so_id)}, cần {mong}")
        goi(nv, "sale.order", "action_confirm", [so_id])
        ten.append(self._kiem_don_thieu(so_id, mong))
        print(f"  {ten[-1]} hết sạch = {mong}: sale, phiếu chờ hàng")

        # Vừa thiếu hàng vừa có nợ quá hạn: NVKD chọn tiếp thì bị giữ, chưa ghi thiếu hàng; Quản lý duyệt cũng bị hỏi.
        kh = self.kh["qua_han"]  # có hóa đơn quá hạn từ case 4
        so_id = self._don_thieu(kh["id"], sp, (5, None))
        w, ctx = self._hop_hoi(nv("sale.order", "action_pl_confirm", [so_id]), so_id, "none")
        res = goi(nv, "pl.sale.shortage.confirm", "action_confirm_anyway", [w], context=ctx)
        so = self._doc_don(so_id)
        kiem(so["state"] == "draft" and so["pl_credit_state"] == "pending" and res.get("tag") == "display_notification",
             f"{so['name']} có nợ quá hạn nhưng {so['state']}/{so['pl_credit_state']}")
        kiem(not self._ghi_thieu(so_id), f"{so['name']} đang bị giữ mà lịch sử đã ghi thiếu hàng")
        kiem(self._canh_bao(self.ql, so_id) == [mong], f"{QL_BAN_HANG} không thấy cảnh báo thiếu hàng")
        w, ctx = self._hop_hoi(self.ql("sale.order", "action_pl_credit_approve_ask", [so_id]), so_id, "pending")
        goi(self.ql, "pl.sale.shortage.confirm", "action_confirm_anyway", [w], context=ctx)
        ten.append(self._kiem_don_thieu(so_id, mong, "approved"))
        print(f"  {ten[-1]} thiếu hàng và nợ quá hạn: pending chưa ghi thiếu, {QL_BAN_HANG} được hỏi rồi duyệt")
        return f"{', '.join(ten)}: cảnh báo khớp số Odoo giữ, có hỏi lại, có ghi lịch sử"

    def chay(self, bang):
        for so_buoc in range(10):
            bang.chay(so_buoc, getattr(self, f"buoc_{so_buoc}"))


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

    ngay_moc = dt.date.fromisoformat(doc_csv(SEED / "don_ban.csv")[0]["ngay"])
    url = args.url.rstrip("/")
    ql = QuanLyDb(url)
    if not os.environ.get("ODOO_PASSWORD"):
        os.environ["ODOO_PASSWORD"] = getpass.getpass("Mật khẩu Odoo của admin: ")
    ql.xoa(args.db)
    ql.nhan_ban(args.src, args.db)
    print(f"Đã nhân bản {args.src} thành {args.db}")
    bang = Bang()
    try:
        CreditHoldCheck(ket_noi(url, args.db), url, args.db, ngay_moc).chay(bang)
    finally:
        bang.in_ra()
        if args.keep:
            print(f"\nGiữ database {args.db}")
        else:
            ql.xoa(args.db)
            print(f"\nĐã xóa {args.db}")
    print("PASS: đủ 9 case giữ đơn công nợ, duyệt/từ chối và cảnh báo thiếu hàng")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        sys.exit(f"FAIL: {e}")
    except xmlrpc.client.Fault as e:
        sys.exit(f"Lỗi từ Odoo: {check_o2c.loi_odoo(e)}")
    except (ConnectionError, OSError) as e:
        sys.exit(f"Không kết nối được Odoo: {e}. Kiểm tra docker compose ps và --url")
