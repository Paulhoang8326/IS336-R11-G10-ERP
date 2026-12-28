#!/usr/bin/env python3
"""Giai đoạn 0 của portal khách hàng: thăm dò pl_moc qua JSON-RPC, chưa viết portal.

Chạy thẳng trên pl_moc (không nhân bản). Những gì script GHI vào pl_moc:
- Cấp quyền portal (portal.wizard > Grant Access) cho 3 khách demo; khách chưa có email thì ghi email
  <mã khách>@portal-demo.test làm login. Đặt mật khẩu test cho user portal vừa tạo.
- Báo giá nháp để thử giá theo bảng giá và mail.activity; xóa ngay sau khi đọc.
Ngoài ra chỉ đọc.

pl_moc chỉ có báo giá nháp (chưa có phiếu xuất, hóa đơn, chuyến), nên sau lượt pl_moc script nhân bản
pl_moc thành pl_portal_spike, trên bản đó xác nhận báo giá của 3 khách demo, lập và xác nhận tuyến, giao
(quán ăn giao thiếu, có backorder), xuất hóa đơn (khách sạn lùi ngày 45 ngày cho quá hạn, tạp hóa thu tiền
ngay), rồi đọc lại 2-3g và xóa bản nhân bản. --no-clone bỏ lượt này, --keep giữ lại bản nhân bản.
Mật khẩu master (nhân bản/xóa database): ODOO_MASTER_PASSWORD hoặc admin_passwd trong config/odoo.conf.

Ba khách demo chọn từ seed/demo/khach_hang.csv và dữ liệu trong pl_moc:
- tạp hóa trả ngay (han_thanh_toan_ngay = 0), ưu tiên khách có nhiều đơn bán nhất;
- khách sạn có hóa đơn đã post, còn nợ, quá hạn (nhiều nợ quá hạn nhất);
- quán ăn, ưu tiên khách có phiếu xuất đã giao và đã xếp chuyến.
Muốn chọn khách khác: --tap-hoa KH0005 --khach-san KH0070 --quan-an KH0001.

Mã khách và login ghi vào portal/backend/.env.example, mật khẩu để placeholder vì file này có trong Git. Mật khẩu
thật chỉ ghi vào portal/backend/.env (ngoài Git; chạy lại thì dùng lại mật khẩu đã ghi), không in ra.
Cuối cùng in bảng: câu hỏi | kết quả | model/field | ghi chú; --out ghi thêm bảng ra file.

    python scripts/portal_spike.py
    python scripts/portal_spike.py --out /tmp/portal_spike.md
    python scripts/portal_spike.py --no-clone   # chỉ lượt pl_moc

Mật khẩu admin Odoo lấy từ ODOO_PASSWORD, không có thì hỏi.
"""

import argparse
import configparser
import csv
import datetime as dt
import getpass
import http.cookiejar
import itertools
import json
import os
import re
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = "http://localhost:8069"
DB = "pl_moc"
ENV_EXAMPLE = ROOT / "portal" / "backend" / ".env.example"
ENV_LOCAL = ENV_EXAMPLE.with_name(".env")
MAT_KHAU_MAU = "dat-mat-khau-rieng"  # placeholder trong .env.example, không bao giờ dùng làm mật khẩu thật
SEED_KHACH = ROOT / "seed" / "demo" / "khach_hang.csv"
EMAIL_DOMAIN = "portal-demo.test"

# khóa trong .env.example -> (nhóm khách trong seed, mô tả)
DEMO = {
    "TAP_HOA": ("Tạp hóa", "tạp hóa trả ngay"),
    "KHACH_SAN": ("Khách sạn", "khách sạn có hóa đơn quá hạn"),
    "QUAN_AN": ("Quán ăn", "quán ăn"),
}


class OdooLoi(Exception):
    """Lỗi Odoo trả về qua JSON-RPC: chỉ giữ tên lớp lỗi và thông điệp, bỏ traceback."""

    def __init__(self, err):
        data = err.get("data") or {}
        self.ten = data.get("name") or err.get("message", "")
        self.thong_diep = (data.get("message") or err.get("message") or "").strip()
        super().__init__(f"{self.ten.rsplit('.', 1)[-1]}: {self.thong_diep}")


class JsonRpc:
    _id = itertools.count(1)

    def __init__(self, url, db):
        self.url, self.db = url, db

    def call(self, service, method, *args):
        body = json.dumps({"jsonrpc": "2.0", "method": "call", "id": next(self._id),
                           "params": {"service": service, "method": method, "args": list(args)}}).encode()
        req = urllib.request.Request(f"{self.url}/jsonrpc", body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            resp = json.load(r)
        if "error" in resp:
            raise OdooLoi(resp["error"])
        return resp.get("result")  # method Odoo trả None thì phản hồi không có khóa result

    def authenticate(self, login, password):
        return self.call("common", "authenticate", self.db, login, password, {})


class Phien:
    """Một user đã đăng nhập: gọi execute_kw bằng uid + mật khẩu của chính user đó."""

    def __init__(self, rpc, login, password):
        self.rpc, self.login, self.password = rpc, login, password
        self.uid = rpc.authenticate(login, password)

    def __call__(self, model, method, *args, **kw):
        return self.rpc.call("object", "execute_kw", self.rpc.db, self.uid, self.password, model, method,
                             list(args), kw)

    def sr(self, model, domain, fields, **kw):
        return self(model, "search_read", domain, fields=fields, **kw)

    def fields(self, model):
        return self(model, "fields_get", attributes=["type", "relation"])


class Http:
    """Phiên web (cookie session_id) để thử tải PDF như trình duyệt."""

    def __init__(self, url):
        self.url = url
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def dang_nhap(self, db, login, password):
        body = json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1,
                           "params": {"db": db, "login": login, "password": password}}).encode()
        req = urllib.request.Request(f"{self.url}/web/session/authenticate", body,
                                     {"Content-Type": "application/json"})
        with self.opener.open(req, timeout=60) as r:
            resp = json.load(r)
        if "error" in resp:
            raise OdooLoi(resp["error"])
        return resp["result"].get("uid")

    def get(self, path):
        """Trả (mã HTTP, content-type, 8 byte đầu, số byte, url cuối sau redirect)."""
        try:
            with self.opener.open(f"{self.url}{path}", timeout=120) as r:
                data = r.read()
                return r.status, r.headers.get("Content-Type", ""), data[:8], len(data), r.geturl()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type", ""), b"", 0, path


def la_pdf(kq):
    ma, ctype, dau, n, _ = kq
    return ma == 200 and "pdf" in ctype and dau.startswith(b"%PDF")


def mo_ta_http(kq):
    ma, ctype, dau, n, url_cuoi = kq
    s = f"HTTP {ma}, {ctype.split(';')[0] or '-'}, {n} byte"
    if la_pdf(kq):
        s += ", là PDF"
    duong_dan = urllib.parse.urlsplit(url_cuoi).path
    if duong_dan and not url_cuoi.startswith("/") and ma == 200 and not la_pdf(kq):
        s += f", trang cuối {duong_dan}"
    return s


# ---------------------------------------------------------------- bảng kết quả

KQ = []


NHAN = {"db": DB}


def ghi(cau, ket_qua, model_field, ghi_chu=""):
    KQ.append((NHAN["db"], cau, ket_qua, model_field, ghi_chu))
    print(f"[{NHAN['db']}] [{cau}] {ket_qua}" + (f" ({ghi_chu})" if ghi_chu else ""))


def thu(ham, *a, **kw):
    """Gọi, trả (kết quả, None) hoặc (None, chuỗi lỗi ngắn)."""
    try:
        return ham(*a, **kw), None
    except OdooLoi as e:
        return None, str(e).splitlines()[0][:300]


def bang_md():
    def o(s):
        return str(s).replace("|", "\\|").replace("\n", " ")
    dong = ["| DB | Câu hỏi | Kết quả | Model/field dùng | Ghi chú |", "|---|---|---|---|---|"]
    dong += ["| " + " | ".join(o(x) for x in r) + " |" for r in KQ]
    return "\n".join(dong)


# ---------------------------------------------------------------- .env, .env.example

def doc_env(path):
    vals = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^([A-Z0-9_]+)=(.*)$", line.strip())
            if m:
                vals[m.group(1)] = m.group(2)
    return vals


def ghi_env(path, tai_khoan):
    """Ghi/cập nhật khối tài khoản demo trong path, giữ nguyên các dòng khác."""
    cu = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    khoa = {f"PORTAL_DEMO_{k}_{t}" for k in DEMO for t in ("REF", "LOGIN", "PASSWORD")}
    giu = [ln for ln in cu if ln.split("=", 1)[0].strip() not in khoa
           and not ln.startswith("# Tài khoản portal demo")]
    while giu and not giu[-1].strip():
        giu.pop()
    khoi = ["# Tài khoản portal demo trên pl_moc, tạo bằng scripts/portal_spike.py. Mật khẩu thật chỉ nằm trong .env."]
    for k, (ref, login, pw) in tai_khoan.items():
        khoi += [f"PORTAL_DEMO_{k}_REF={ref}", f"PORTAL_DEMO_{k}_LOGIN={login}", f"PORTAL_DEMO_{k}_PASSWORD={pw}"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(giu + ([""] if giu else []) + khoi) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- chọn khách

def chon_khach(ad, args, hom_nay):
    with SEED_KHACH.open(encoding="utf-8") as f:
        seed = list(csv.DictReader(f))
    nhom_ref = {}
    for r in seed:
        nhom_ref.setdefault(r["nhom_khach"], []).append(r)
    ref_tra_ngay = {r["ma_kh"] for r in seed if (r["han_thanh_toan_ngay"] or "0").strip() in ("0", "")}

    def partner_theo_ref(refs):
        return ad.sr("res.partner", [("ref", "in", list(refs)), ("parent_id", "=", False)],
                     ["ref", "name", "email", "user_id", "property_product_pricelist", "commercial_partner_id"])

    def dem_don(ids):
        dem = dict.fromkeys(ids, 0)
        for so in ad.sr("sale.order", [("partner_id", "child_of", ids)], ["partner_id"]):
            for pid in ids:  # partner_id có thể là địa chỉ con; quy về khách cha theo danh sách
                if so["partner_id"][0] == pid:
                    dem[pid] += 1
        return dem

    chon = {}
    # 1. tạp hóa trả ngay
    if args.tap_hoa:
        ds = partner_theo_ref([args.tap_hoa])
    else:
        ds = partner_theo_ref([r["ma_kh"] for r in nhom_ref["Tạp hóa"] if r["ma_kh"] in ref_tra_ngay])
    kiem(ds, "không tìm thấy tạp hóa trả ngay trong pl_moc")
    dem = dem_don([p["id"] for p in ds])
    chon["TAP_HOA"] = max(ds, key=lambda p: (dem[p["id"]], -p["id"]))

    # 2. khách sạn có hóa đơn quá hạn
    if args.khach_san:
        ds = partner_theo_ref([args.khach_san])
    else:
        ds = partner_theo_ref([r["ma_kh"] for r in nhom_ref["Khách sạn"]])
    kiem(ds, "không tìm thấy khách sạn trong pl_moc")
    hd = ad.sr("account.move", [("commercial_partner_id", "in", [p["id"] for p in ds]),
                                ("move_type", "=", "out_invoice"), ("state", "=", "posted"),
                                ("amount_residual", ">", 0), ("invoice_date_due", "<", str(hom_nay))],
               ["commercial_partner_id", "amount_residual"])
    no = {}
    for h in hd:
        no[h["commercial_partner_id"][0]] = no.get(h["commercial_partner_id"][0], 0) + h["amount_residual"]
    if no:
        pid = max(no, key=no.get)
        chon["KHACH_SAN"] = next(p for p in ds if p["id"] == pid)
    else:
        dem = dem_don([p["id"] for p in ds])
        chon["KHACH_SAN"] = max(ds, key=lambda p: (dem[p["id"]], -p["id"]))
        print("CẢNH BÁO: không khách sạn nào có hóa đơn quá hạn; chọn khách sạn nhiều đơn nhất")
    chon["_khach_san_qua_han"] = bool(no)

    # 3. quán ăn: ưu tiên có phiếu xuất done đã xếp chuyến
    if args.quan_an:
        ds = partner_theo_ref([args.quan_an])
    else:
        ds = partner_theo_ref([r["ma_kh"] for r in nhom_ref["Quán ăn"]])
    kiem(ds, "không tìm thấy quán ăn trong pl_moc")
    ids = [p["id"] for p in ds]
    co_tuyen = "pl_trip_id" in ad.fields("stock.picking")
    pk = ad.sr("stock.picking", [("partner_id", "child_of", ids), ("picking_type_code", "=", "outgoing")],
               ["partner_id", "state"] + (["pl_trip_id"] if co_tuyen else []))
    diem = dict.fromkeys(ids, 0)
    for p in pk:
        if p["partner_id"] and p["partner_id"][0] in diem:
            diem[p["partner_id"][0]] += 1 + (10 if p["state"] == "done" else 0) + (
                100 if co_tuyen and p.get("pl_trip_id") else 0)
    dem = dem_don(ids)
    chon["QUAN_AN"] = max(ds, key=lambda p: (diem[p["id"]], dem[p["id"]], -p["id"]))
    return chon


def kiem(dung, thong_diep):
    if not dung:
        sys.exit(f"DỪNG: {thong_diep}")


# ---------------------------------------------------------------- 1. cấp quyền portal

def go_portal(ad, ref):
    """Thu hồi quyền portal của khách demo cũ (đổi khách demo khi chạy lại)."""
    p = ad.sr("res.partner", [("ref", "=", ref), ("parent_id", "=", False)], ["id"])
    if not p:
        return
    wiz = ad("portal.wizard", "create", {"partner_ids": [(6, 0, [p[0]["id"]])]})
    for d in ad.sr("portal.wizard.user", [("wizard_id", "=", wiz)], ["is_portal"]):
        if d["is_portal"]:
            ad("portal.wizard.user", "action_revoke_access", [d["id"]])
            print(f"Đã thu hồi quyền portal của khách demo cũ {ref}")


def cap_portal(ad, partner, mat_khau_cu):
    """Grant portal access cho partner; trả (login, mật khẩu, ghi chú)."""
    ghi_chu = []
    email = partner["email"]
    if not email:
        email = f"{partner['ref'].lower()}@{EMAIL_DOMAIN}"
        ad("res.partner", "write", [partner["id"]], {"email": email})
        ghi_chu.append(f"partner chưa có email, đã ghi {email}")

    wiz = ad("portal.wizard", "create", {"partner_ids": [(6, 0, [partner["id"]])]})
    dong = ad.sr("portal.wizard.user", [("wizard_id", "=", wiz)], ["partner_id", "email", "is_portal", "user_id"])
    kiem(len(dong) == 1, f"portal.wizard sinh {len(dong)} dòng cho {partner['ref']}")
    if dong[0]["is_portal"]:
        ghi_chu.append("đã là user portal từ trước")
    else:
        ad("portal.wizard.user", "action_grant_access", [dong[0]["id"]])
        ghi_chu.append("portal.wizard.user.action_grant_access OK")

    users = ad.sr("res.users", [("partner_id", "=", partner["id"])], ["login", "share"],
                  context={"active_test": False})
    kiem(users, f"không có res.users cho {partner['ref']} sau khi grant")
    u = users[0]
    pw = mat_khau_cu or secrets.token_urlsafe(12)
    ad("res.users", "write", [u["id"]], {"password": pw})
    return u["login"], pw, u["id"], "; ".join(ghi_chu)


# ---------------------------------------------------------------- chạy

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default=URL)
    ap.add_argument("--db", default=DB)
    ap.add_argument("--admin", default="admin", help="user kỹ thuật dùng cho giai đoạn 0")
    ap.add_argument("--tap-hoa")
    ap.add_argument("--khach-san")
    ap.add_argument("--quan-an")
    ap.add_argument("--out", help="ghi bảng kết quả (markdown) ra file này")
    ap.add_argument("--no-clone", dest="clone", action="store_false",
                    help="không chạy lượt bản nhân bản (pl_moc chưa có phiếu xuất/hóa đơn thì 3b-3g không có dữ liệu)")
    ap.add_argument("--keep", action="store_true", help="giữ database nhân bản để xem trên giao diện")
    args = ap.parse_args()

    rpc = JsonRpc(args.url, args.db)
    pw_admin = os.environ.get("ODOO_PASSWORD") or getpass.getpass(f"Mật khẩu Odoo của {args.admin}: ")
    ad = Phien(rpc, args.admin, pw_admin)
    kiem(ad.uid, f"admin đăng nhập {args.db} thất bại")
    phien_ban = rpc.call("common", "version")["server_version"]
    print(f"Odoo {phien_ban}, db {args.db}, admin uid {ad.uid}")
    hom_nay = dt.date.today()

    # ------------------------------------------------ 1. cấp quyền portal + authenticate
    chon = chon_khach(ad, args, hom_nay)
    env_cu = {**doc_env(ENV_EXAMPLE), **doc_env(ENV_LOCAL)}
    tai_khoan, phien = {}, {}
    for k, (nhom, mo_ta) in DEMO.items():
        p = chon[k]
        ref_cu = env_cu.get(f"PORTAL_DEMO_{k}_REF")
        if ref_cu and ref_cu != p["ref"]:
            go_portal(ad, ref_cu)
        pw_cu = env_cu.get(f"PORTAL_DEMO_{k}_PASSWORD") if ref_cu == p["ref"] else None
        if pw_cu == MAT_KHAU_MAU:
            pw_cu = None
        login, pw, uid_user, gc = cap_portal(ad, p, pw_cu)
        tai_khoan[k] = (p["ref"], login, pw)
        uid = rpc.authenticate(login, pw)
        ghi(f"1. Grant portal + authenticate ({mo_ta})",
            f"{p['ref']} {p['name']}: login {login}, authenticate trả uid={uid}"
            + (" (khớp res.users)" if uid == uid_user else f" (res.users id {uid_user})"),
            "portal.wizard(partner_ids) > portal.wizard.user.action_grant_access; res.users.password; "
            "common.authenticate",
            gc)
        if uid:
            phien[k] = Phien(rpc, login, pw)
    ghi_env(ENV_EXAMPLE, {k: (ref, login, MAT_KHAU_MAU) for k, (ref, login, _) in tai_khoan.items()})
    if not ENV_LOCAL.exists():
        ENV_LOCAL.write_text(ENV_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    ghi_env(ENV_LOCAL, tai_khoan)
    ENV_LOCAL.chmod(0o600)
    print(f"Đã ghi login vào {ENV_EXAMPLE.relative_to(ROOT)}, mật khẩu test vào {ENV_LOCAL.relative_to(ROOT)}")
    if not chon["_khach_san_qua_han"]:
        ghi("1. Khách sạn có hóa đơn quá hạn", "KHÔNG có khách sạn nào trong pl_moc có hóa đơn post còn nợ "
            f"quá hạn (so với {hom_nay})", "account.move", "đã chọn khách sạn nhiều đơn nhất thay thế")
    sai = rpc.authenticate(tai_khoan["TAP_HOA"][1], "sai-mat-khau")
    ghi("1. authenticate sai mật khẩu", f"trả {sai!r}", "common.authenticate", "không ném lỗi, trả False")

    tham_do(ad, rpc, args, chon, phien, tai_khoan, pw_admin, hom_nay)
    thu_gia(ad, chon)

    if args.clone:
        ban_sao(args, chon, tai_khoan, pw_admin, hom_nay)

    # ------------------------------------------------ in bảng
    md = bang_md()
    print("\n" + md)
    if args.out:
        Path(args.out).write_text(md + "\n", encoding="utf-8")
        print(f"\nĐã ghi bảng vào {args.out}")


def tham_do(ad, rpc, args, chon, phien, tai_khoan, pw_admin, hom_nay):
    # ------------------------------------------------ 2. uid -> partner -> commercial partner
    for k, ph in phien.items():
        u, loi = thu(ph, "res.users", "read", [ph.uid], ["partner_id", "share"])
        if loi:
            ghi("2. uid → partner_id (user portal tự đọc)", f"LỖI {loi}", "res.users.read")
        u = ad("res.users", "read", [ph.uid], ["partner_id", "share", "groups_id"])[0]
        cp = ad("res.partner", "read", [u["partner_id"][0]], ["commercial_partner_id", "is_company", "parent_id"])[0]
        tu_doc = "" if loi else "user portal tự đọc được res.users của mình; "
        ghi(f"2. uid → partner → commercial ({chon[k]['ref']})",
            f"uid {ph.uid} → partner {u['partner_id'][0]} → commercial {cp['commercial_partner_id'][0]} "
            f"(share={u['share']})",
            "res.users.partner_id, res.partner.commercial_partner_id",
            tu_doc + ("partner là công ty, commercial = chính nó" if cp["is_company"] and not cp["parent_id"] else ""))
        chon[k]["cp"] = cp["commercial_partner_id"][0]

    # ------------------------------------------------ 3a-3e cho từng khách
    f_so = ad.fields("sale.order")
    f_pk = ad.fields("stock.picking")
    f_ml = ad.fields("stock.move.line")
    co_delivery_status = "delivery_status" in f_so
    co_tuyen = "pl_trip_id" in f_pk
    for k, p in ((k, chon[k]) for k in DEMO):
        cp, ten = p["cp"], p["ref"]
        # a) sale.order
        fso = ["name", "state", "date_order", "commitment_date", "invoice_status", "amount_total", "user_id",
               "pricelist_id", "origin"] + (["delivery_status"] if co_delivery_status else [])
        don = ad.sr("sale.order", [("partner_id", "child_of", cp)], fso, order="date_order desc")
        trang_thai = {}
        for d in don:
            khoa = d["state"] + (f"/{d['delivery_status']}" if co_delivery_status else "")
            trang_thai[khoa] = trang_thai.get(khoa, 0) + 1
        ghi(f"3a. sale.order ({ten})", f"{len(don)} đơn; state/delivery_status: {trang_thai or '-'}",
            "sale.order [partner_id child_of commercial]; state, delivery_status, invoice_status, commitment_date",
            "")
        # portal user tự đọc sale.order
        if k in phien:
            n, loi = thu(phien[k], "sale.order", "search_count", [])
            ghi(f"3a'. user portal tự search sale.order ({ten})",
                f"LỖI {loi}" if loi else f"thấy {n} đơn (admin thấy {len(don)} đơn của khách)",
                "sale.order.search_count bằng uid portal", "record rule portal lọc theo khách" if not loi else "")

        # b) stock.picking outgoing
        fpk = ["name", "state", "sale_id", "scheduled_date", "date_done", "backorder_id", "partner_id"] + (
            ["pl_trip_id", "pl_stop_sequence"] if co_tuyen else [])
        pk = ad.sr("stock.picking", [("sale_id", "in", [d["id"] for d in don]), ("picking_type_code", "=", "outgoing")],
                   fpk, order="id")
        st = {}
        for x in pk:
            st[x["state"]] = st.get(x["state"], 0) + 1
        so_bo = sum(1 for x in pk if x["backorder_id"])
        ghi(f"3b. phiếu xuất ({ten})", f"{len(pk)} phiếu; state: {st or '-'}; {so_bo} phiếu là backorder",
            "stock.picking [sale_id in đơn, picking_type_code=outgoing]; state, backorder_id, date_done", "")
        if k in phien:
            n, loi = thu(phien[k], "stock.picking", "search_count", [])
            ghi(f"3b'. user portal tự search stock.picking ({ten})", f"LỖI {loi}" if loi else f"thấy {n} phiếu",
                "stock.picking bằng uid portal", "")

        # c) move line đã giao: lô, HSD
        fml = ["picking_id", "product_id", "lot_id", "quantity", "state"] + (
            ["expiration_date"] if "expiration_date" in f_ml else [])
        ml = ad.sr("stock.move.line", [("picking_id", "in", [x["id"] for x in pk]), ("state", "=", "done")], fml)
        lot_ids = list({m["lot_id"][0] for m in ml if m["lot_id"]})
        lots = {x["id"]: x for x in ad("stock.lot", "read", lot_ids, ["name", "expiration_date"])} if lot_ids else {}
        khop = sum(1 for m in ml if m["lot_id"] and "expiration_date" in m
                   and m["expiration_date"] == lots[m["lot_id"][0]]["expiration_date"])
        vi_du = ""
        if ml and ml[0]["lot_id"]:
            m0 = ml[0]
            vi_du = (f"vd {m0['picking_id'][1]}: {m0['product_id'][1][:40]} lô {lots[m0['lot_id'][0]]['name']} "
                     f"HSD {lots[m0['lot_id'][0]]['expiration_date']}")
        ghi(f"3c. lô/HSD đã giao ({ten})",
            f"{len(ml)} move line done, {sum(1 for m in ml if m['lot_id'])} có lô, {len(lot_ids)} lô khác nhau; "
            f"move_line.expiration_date = lot.expiration_date ở {khop}/{sum(1 for m in ml if m['lot_id'])} dòng"
            + (f"; {vi_du}" if vi_du else ""),
            "stock.move.line [picking_id in phiếu, state=done]; lot_id, quantity, expiration_date; "
            "stock.lot.expiration_date",
            "" if "expiration_date" in f_ml else "stock.move.line không có expiration_date: lấy từ stock.lot")
        if k in phien:
            n, loi = thu(phien[k], "stock.move.line", "search_count", [])
            ghi(f"3c'. user portal tự search stock.move.line ({ten})", f"LỖI {loi}" if loi else f"thấy {n} dòng",
                "stock.move.line bằng uid portal", "")

        # d) tuyến
        if co_tuyen:
            co_chuyen = [x for x in pk if x.get("pl_trip_id")]
            if co_chuyen:
                x = co_chuyen[-1]
                trip = ad("pl.delivery.trip", "read", [x["pl_trip_id"][0]],
                          ["vehicle_id", "date", "stop_count", "state", "plan_id", "batch_id"])[0]
                xe = ad("pl.vehicle", "read", [trip["vehicle_id"][0]], ["code", "name"])[0]
                ghi(f"3d. tuyến ({ten})",
                    f"{len(co_chuyen)}/{len(pk)} phiếu đã xếp chuyến; vd {x['name']}: xe {xe['code']} ({xe['name']}), "
                    f"điểm {x['pl_stop_sequence']}/{trip['stop_count']}, ngày giao {trip['date']}, "
                    f"kế hoạch {trip['plan_id'][1]} ({trip['state']})",
                    "stock.picking.pl_trip_id, pl_stop_sequence → pl.delivery.trip.vehicle_id/date/stop_count/state "
                    "→ pl.vehicle.code/name",
                    "chỉ có sau khi kế hoạch Confirm; trip.maps_url/stop_ids chứa cả tuyến: KHÔNG trả ra portal")
            else:
                ghi(f"3d. tuyến ({ten})", f"0/{len(pk)} phiếu có pl_trip_id",
                    "stock.picking.pl_trip_id", "khách này chưa có phiếu nào thuộc kế hoạch đã xác nhận")
            if k in phien:
                n, loi = thu(phien[k], "pl.delivery.trip", "search_count", [])
                ghi(f"3d'. user portal tự đọc pl.delivery.trip ({ten})", f"LỖI {loi}" if loi else f"thấy {n}",
                    "pl.delivery.trip bằng uid portal", "ACL chỉ cho stock.group_stock_user")
        else:
            ghi("3d. tuyến", "stock.picking không có pl_trip_id", "-", "pl_delivery_route chưa cài trên db?")

        # e) hóa đơn
        hd = ad.sr("account.move", [("commercial_partner_id", "=", cp), ("move_type", "in", ["out_invoice", "out_refund"]),
                                    ("state", "=", "posted")],
                   ["name", "move_type", "amount_total", "amount_residual", "amount_residual_signed",
                    "invoice_date", "invoice_date_due", "payment_state"], order="invoice_date_due")
        con_no = [h for h in hd if h["amount_residual"]]
        qua_han = [h for h in con_no if h["move_type"] == "out_invoice" and h["invoice_date_due"]
                   and h["invoice_date_due"] < str(hom_nay)]
        tong = sum(h["amount_residual_signed"] for h in hd)
        credit = ad("res.partner", "read", [cp], ["credit"])[0]["credit"]
        ps = {}
        for h in hd:
            ps[h["payment_state"]] = ps.get(h["payment_state"], 0) + 1
        ghi(f"3e. hóa đơn ({ten})",
            f"{len(hd)} hóa đơn/credit note post; payment_state: {ps or '-'}; {len(con_no)} còn nợ, {len(qua_han)} quá hạn"
            + (f" (cũ nhất đến hạn {qua_han[0]['invoice_date_due']}, {(hom_nay - dt.date.fromisoformat(qua_han[0]['invoice_date_due'])).days} ngày)" if qua_han else "")
            + f"; tổng amount_residual_signed = {tong:,.0f}; res.partner.credit = {credit:,.0f}",
            "account.move [commercial_partner_id, move_type in (out_invoice,out_refund), state=posted]; "
            "amount_residual(_signed), invoice_date_due, payment_state",
            "out_refund dùng amount_residual_signed (âm) để trừ nợ")
        p["hoa_don"] = hd
        if k in phien:
            n, loi = thu(phien[k], "account.move", "search_count", [])
            ghi(f"3e'. user portal tự search account.move ({ten})", f"LỖI {loi}" if loi else f"thấy {n}",
                "account.move bằng uid portal", "")

    # ------------------------------------------------ chéo khách: user A đọc đơn của B
    a, b = "TAP_HOA", "KHACH_SAN"
    don_b = ad("sale.order", "search", [("partner_id", "child_of", chon[b]["cp"])], limit=1)
    if a in phien and don_b:
        r, loi = thu(phien[a], "sale.order", "read", don_b, ["name"])
        ghi("Chéo khách: user portal A đọc sale.order của B qua RPC",
            f"LỖI {loi}" if loi else f"ĐỌC ĐƯỢC {r}", "sale.order.read bằng uid portal A",
            "record rule portal chặn" if loi else "NGUY HIỂM: record rule không chặn")


    # ------------------------------------------------ 3g. PDF hóa đơn
    thu_pdf(ad, rpc, args, chon, tai_khoan, pw_admin)


def thu_gia(ad, chon):
    """3f: tạo báo giá nháp không truyền price_unit, so với bảng giá; thử commitment_date và mail.activity.

    Khách có dòng giá cố định (khách sạn): một dòng đủ số lượng tối thiểu, một dòng 1 đơn vị (dưới mức tối
    thiểu). Khách không có dòng giá nào (tạp hóa): giá phải là giá niêm yết. Xóa đơn thử ngay sau khi đọc.
    """
    lan_dau = True
    for k in ("KHACH_SAN", "TAP_HOA"):
        p = chon[k]
        cp = p["cp"]
        partner = ad("res.partner", "read", [cp], ["property_product_pricelist", "user_id"])[0]
        pl = partner["property_product_pricelist"]
        so_dong_gia = ad("product.pricelist.item", "search_count", [("pricelist_id", "=", pl[0])]) if pl else 0
        item = ad.sr("product.pricelist.item", [("pricelist_id", "=", pl[0]), ("applied_on", "=", "1_product"),
                                                ("compute_price", "=", "fixed"),
                                                ("product_tmpl_id.sale_ok", "=", True)],
                     ["product_tmpl_id", "fixed_price", "min_quantity"], order="min_quantity desc", limit=1) if pl else []
        if item:
            item = item[0]
            sp = ad.sr("product.product", [("product_tmpl_id", "=", item["product_tmpl_id"][0])],
                       ["display_name", "lst_price"], limit=1)[0]
            dong = [max(1.0, item["min_quantity"]), 1.0] if item["min_quantity"] > 1 else [1.0]
        else:
            sp = ad.sr("product.product", [("sale_ok", "=", True)], ["display_name", "lst_price"], limit=1)[0]
            dong = [1.0]
        so_id = act_id = None
        try:
            vals = {"partner_id": cp, "origin": "Portal",
                    "order_line": [(0, 0, {"product_id": sp["id"], "product_uom_qty": q}) for q in dong]}
            if partner["user_id"]:
                vals["user_id"] = partner["user_id"][0]
            so_id = ad("sale.order", "create", vals)
            so = ad("sale.order", "read", [so_id], ["name", "state", "pricelist_id", "user_id", "origin",
                                                    "order_line"])[0]
            lines = ad("sale.order.line", "read", so["order_line"], ["price_unit", "product_uom_qty"])
            mo_ta = []
            dung = True
            for ln in lines:
                if item and ln["product_uom_qty"] >= item["min_quantity"]:
                    mong, nguon = item["fixed_price"], f"bảng giá (SL tối thiểu {item['min_quantity']:g})"
                else:
                    mong, nguon = sp["lst_price"], "giá niêm yết"
                ok = abs(ln["price_unit"] - mong) < 0.005
                dung &= ok
                mo_ta.append(f"SL {ln['product_uom_qty']:g}: price_unit {ln['price_unit']:,.0f} "
                             f"{'=' if ok else '≠'} {nguon} {mong:,.0f}")
            ghi(f"3f. báo giá nháp không truyền price_unit ({p['ref']})",
                f"{so['name']} state={so['state']}, origin={so['origin']}, pricelist "
                f"{so['pricelist_id'][1] if so['pricelist_id'] else '-'} ({so_dong_gia} dòng giá); "
                f"{sp['display_name'][:35]}: " + "; ".join(mo_ta)
                + (" → Odoo tự tính đúng" if dung else " → KHÔNG khớp"),
                "sale.order.create(partner_id, origin, order_line[(0,0,{product_id, product_uom_qty})]); "
                "sale.order.line.price_unit; product.pricelist.item.fixed_price/min_quantity",
                "pricelist_id tự lấy từ partner.property_product_pricelist; user_id = "
                f"{so['user_id'][1] if so['user_id'] else 'trống'} "
                f"({'partner.user_id' if partner['user_id'] else 'khách chưa có salesperson res.partner.user_id; Odoo gán user đang gọi API'})")

            if lan_dau:
                lan_dau = False
                ngay = dt.datetime.combine(dt.date.today() + dt.timedelta(days=1), dt.time(8)) - dt.timedelta(hours=7)
                ad("sale.order", "write", [so_id], {"commitment_date": ngay.strftime("%Y-%m-%d %H:%M:%S")})
                cd = ad("sale.order", "read", [so_id], ["commitment_date"])[0]["commitment_date"]
                ghi("3f'. commitment_date trên báo giá nháp", f"ghi được: {cd} (UTC)", "sale.order.commitment_date",
                    "Datetime lưu UTC; 08:00 giờ VN = 01:00 UTC")
                model_id = ad("ir.model", "search", [("model", "=", "sale.order")])[0]
                todo = ad.sr("ir.model.data", [("module", "=", "mail"), ("name", "=", "mail_activity_data_todo")],
                             ["res_id"])
                nguoi = partner["user_id"][0] if partner["user_id"] else ad.uid
                act_id, loi = thu(ad, "mail.activity", "create", {
                    "res_model_id": model_id, "res_id": so_id, "summary": "Duyệt đơn từ portal",
                    "activity_type_id": todo[0]["res_id"] if todo else False, "user_id": nguoi})
                ghi("3f''. mail.activity 'Duyệt đơn từ portal'", f"LỖI {loi}" if loi else f"tạo được id {act_id}",
                    "mail.activity(res_model_id=sale.order, res_id, activity_type_id=mail.mail_activity_data_todo, "
                    "user_id)", "" if partner["user_id"] else "thử giao cho admin vì khách chưa có salesperson")
        finally:
            if act_id:
                thu(ad, "mail.activity", "unlink", [act_id])
            if so_id:
                _, loi = thu(ad, "sale.order", "unlink", [so_id])
                con = ad("sale.order", "search_count", [("id", "=", so_id)])
                ghi(f"3f. dọn đơn thử ({p['ref']})", f"LỖI {loi}" if loi else ("đã xóa" if not con else "CÒN đơn thử"),
                    "sale.order.unlink", "")


def thu_pdf(ad, rpc, args, chon, tai_khoan, pw_admin):
    # khách có hóa đơn: ưu tiên khách sạn
    k = next((k for k in ("KHACH_SAN", "TAP_HOA", "QUAN_AN")
              if any(h["move_type"] == "out_invoice" for h in chon[k]["hoa_don"])), None)
    if not k:
        ghi("3g. PDF hóa đơn", "không khách demo nào có hóa đơn post để thử", "-", "")
        return
    hd = next(h for h in chon[k]["hoa_don"] if h["move_type"] == "out_invoice")
    rep = ad.sr("ir.actions.report", [("model", "=", "account.move"), ("report_type", "=", "qweb-pdf")],
                ["report_name", "name"])
    ten_rep = "account.report_invoice"
    if not any(r["report_name"] == ten_rep for r in rep):
        ten_rep = rep[0]["report_name"]

    # RPC: phương thức render là private
    _, loi = thu(ad, "ir.actions.report", "_render_qweb_pdf", ten_rep, [hd["id"]])
    ghi("3g. render PDF qua RPC (execute_kw)", f"LỖI {loi}" if loi else "được",
        "ir.actions.report._render_qweb_pdf", "Odoo chặn gọi phương thức bắt đầu bằng _ qua RPC")
    act, loi = thu(ad, "ir.actions.report", "search_read", [("report_name", "=", ten_rep)], fields=["id"])
    if act:
        r, loi = thu(ad, "ir.actions.report", "report_action", [act[0]["id"]], [hd["id"]])
        ghi("3g. ir.actions.report.report_action qua RPC", f"LỖI {loi}" if loi else
            f"chỉ trả action {r.get('type') if isinstance(r, dict) else type(r).__name__}, không có nội dung PDF",
            "ir.actions.report.report_action", "")

    # session admin (user kỹ thuật) GET /report/pdf
    h_ad = Http(args.url)
    h_ad.dang_nhap(args.db, args.admin, pw_admin)
    kq = h_ad.get(f"/report/pdf/{ten_rep}/{hd['id']}")
    ghi("3g. session user kỹ thuật GET /report/pdf", mo_ta_http(kq), f"/web/session/authenticate → /report/pdf/{ten_rep}/<id>",
        f"hóa đơn {hd['name']}")

    # session user portal
    ref, login, pw = tai_khoan[k]
    h = Http(args.url)
    uid = h.dang_nhap(args.db, login, pw)
    kq = h.get(f"/my/invoices/{hd['id']}?report_type=pdf&download=true")
    ghi(f"3g. session user portal {ref} GET /my/invoices/<id>?report_type=pdf", mo_ta_http(kq),
        "/web/session/authenticate (portal) → controller portal account", f"uid session {uid}")
    kq = h.get(f"/report/pdf/{ten_rep}/{hd['id']}")
    ghi(f"3g. session user portal {ref} GET /report/pdf", mo_ta_http(kq), f"/report/pdf/{ten_rep}/<id>", "")

    # access_token qua get_portal_url
    url, loi = thu(ad, "account.move", "get_portal_url", [hd["id"]], report_type="pdf", download=True)
    if loi:
        ghi("3g. access_token qua get_portal_url", f"LỖI {loi}", "account.move.get_portal_url", "")
    else:
        kq = Http(args.url).get(url)
        ghi("3g. URL có access_token, không đăng nhập, không chọn DB", mo_ta_http(kq),
            "account.move.get_portal_url(report_type='pdf', download=True) → /my/invoices/<id>?access_token=…",
            "máy có nhiều database, request chưa có session không biết dùng DB nào")
        h_tok = Http(args.url)
        h_tok.get(f"/web/login?db={args.db}")  # chỉ chọn DB cho session, không đăng nhập
        kq = h_tok.get(url)
        ghi("3g. URL có access_token, không đăng nhập, session đã chọn DB", mo_ta_http(kq),
            "GET /web/login?db=… rồi GET URL access_token", "get_portal_url tự sinh access_token (portal.mixin)")

    # chéo khách: portal của khách khác tải hóa đơn này
    khac = next(x for x in ("TAP_HOA", "QUAN_AN", "KHACH_SAN") if x != k)
    h2 = Http(args.url)
    h2.dang_nhap(args.db, tai_khoan[khac][1], tai_khoan[khac][2])
    kq = h2.get(f"/my/invoices/{hd['id']}?report_type=pdf&download=true")
    ghi(f"3g. chéo khách: portal {tai_khoan[khac][0]} tải PDF hóa đơn của {ref}", mo_ta_http(kq),
        "/my/invoices/<id>?report_type=pdf", "phải KHÔNG ra PDF")


# ---------------------------------------------------------------- lượt bản nhân bản

DB_SAO = "pl_portal_spike"


def mat_khau_master():
    mk = os.environ.get("ODOO_MASTER_PASSWORD")
    if mk:
        return mk
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(ROOT / "config" / "odoo.conf", encoding="utf-8")
    mk = cfg.get("options", "admin_passwd", fallback=None)
    kiem(mk, "thiếu mật khẩu master: đặt ODOO_MASTER_PASSWORD hoặc tạo config/odoo.conf")
    return mk


def utc_vn(ngay, gio):
    return (dt.datetime.combine(ngay, dt.time(gio)) - dt.timedelta(hours=7)).strftime("%Y-%m-%d %H:%M:%S")


def validate(ad, pick_id, thieu):
    """Đánh dấu đã lấy hàng theo số đã giữ rồi Validate. thieu=True: bớt 1 đơn vị ở dòng đầu, tạo backorder."""
    if thieu:
        ml = ad.sr("stock.move.line", [("picking_id", "=", pick_id), ("quantity", ">", 1)], ["quantity"], limit=1)
        if ml:
            ad("stock.move.line", "write", [ml[0]["id"]], {"quantity": ml[0]["quantity"] - 1})
    moves = ad("stock.move", "search", [("picking_id", "=", pick_id)])
    ad("stock.move", "write", moves, {"picked": True})
    kq = ad("stock.picking", "button_validate", [pick_id])
    if isinstance(kq, dict) and kq.get("res_model") == "stock.backorder.confirmation":
        ctx = kq.get("context", {})
        wiz = ad("stock.backorder.confirmation", "create", {"pick_ids": [(4, pick_id)]}, context=ctx)
        ad("stock.backorder.confirmation", "process", [wiz], context=ctx)
    return ad("stock.picking", "read", [pick_id], ["name", "state"])[0]


def xuat_hoa_don(ad, so_id, ngay_hd=None, thu_tien=False):
    ctx = {"active_model": "sale.order", "active_ids": [so_id], "active_id": so_id}
    cu = set(ad("sale.order", "read", [so_id], ["invoice_ids"])[0]["invoice_ids"])
    wiz = ad("sale.advance.payment.inv", "create", {"advance_payment_method": "delivered"}, context=ctx)
    ad("sale.advance.payment.inv", "create_invoices", [wiz], context=ctx)
    moi = sorted(set(ad("sale.order", "read", [so_id], ["invoice_ids"])[0]["invoice_ids"]) - cu)
    if ngay_hd:
        ad("account.move", "write", moi, {"invoice_date": str(ngay_hd)})
    ad("account.move", "action_post", moi)
    if thu_tien:
        ctx = {"active_model": "account.move", "active_ids": moi}
        pw = ad("account.payment.register", "create", {}, context=ctx)
        ad("account.payment.register", "action_create_payments", [pw], context=ctx)
    return ad("account.move", "read", moi, ["name", "invoice_date", "invoice_date_due", "payment_state"])


def chuan_bi(ad, chon, hom_nay):
    """Trên bản nhân bản: đẩy báo giá của 3 khách demo qua xác nhận → lập tuyến → giao → hóa đơn."""
    don = {}
    for k in DEMO:
        ids = ad("sale.order", "search", [("partner_id", "child_of", chon[k]["cp"]), ("state", "in", ["draft", "sent"])])
        kiem(ids, f"{chon[k]['ref']} không có báo giá nào để xác nhận trên bản nhân bản")
        ad("sale.order", "action_confirm", ids)
        don[k] = ids
    pk = ad.sr("stock.picking", [("sale_id", "in", [i for v in don.values() for i in v]),
                                 ("picking_type_code", "=", "outgoing"), ("state", "not in", ["done", "cancel"])],
               ["sale_id", "picking_type_id"])
    ad("stock.picking", "action_assign", [x["id"] for x in pk])
    ad("stock.picking", "write", [x["id"] for x in pk], {"scheduled_date": utc_vn(hom_nay, 8)})
    st = ad.sr("stock.picking", [("id", "in", [x["id"] for x in pk])], ["name", "state"])
    ghi("Chuẩn bị: xác nhận đơn + giữ hàng", ", ".join(f"{x['name']} {x['state']}" for x in st),
        "sale.order.action_confirm, stock.picking.action_assign", "chỉ đơn của 3 khách demo")

    kho = ad("stock.picking.type", "read", [pk[0]["picking_type_id"][0]], ["warehouse_id"])[0]["warehouse_id"][0]
    plan = ad("pl.delivery.plan", "create", {"date": str(hom_nay), "warehouse_id": kho})
    ad("pl.delivery.plan", "action_compute_routes", [plan])
    ad("pl.delivery.plan", "action_confirm", [plan])
    pl = ad("pl.delivery.plan", "read", [plan], ["name", "state", "trip_count", "unassigned_count"])[0]
    ghi("Chuẩn bị: lập tuyến", f"{pl['name']} {pl['state']}, {pl['trip_count']} chuyến, {pl['unassigned_count']} chưa xếp",
        "pl.delivery.plan.action_compute_routes / action_confirm", "")

    ket_qua = []
    for k in DEMO:
        for x in [x for x in pk if x["sale_id"][0] in don[k]]:
            r = validate(ad, x["id"], thieu=(k == "QUAN_AN"))
            ket_qua.append(f"{chon[k]['ref']} {r['name']} {r['state']}" + (" (giao thiếu, có backorder)" if k == "QUAN_AN" else ""))
    ghi("Chuẩn bị: giao hàng", "; ".join(ket_qua), "stock.move.picked, stock.picking.button_validate, "
        "stock.backorder.confirmation.process", "")

    hd = []
    for k in DEMO:
        for so_id in don[k]:
            if k == "KHACH_SAN":
                r, loi = thu(xuat_hoa_don, ad, so_id, ngay_hd=hom_nay - dt.timedelta(days=45))
            else:
                r, loi = thu(xuat_hoa_don, ad, so_id, thu_tien=(k == "TAP_HOA"))
            hd.append(f"{chon[k]['ref']}: " + (f"LỖI {loi}" if loi else ", ".join(
                f"{h['name']} ngày {h['invoice_date']} hạn {h['invoice_date_due']} {h['payment_state']}" for h in r)))
    ghi("Chuẩn bị: hóa đơn", "; ".join(hd), "sale.advance.payment.inv, account.move.action_post, "
        "account.payment.register", "khách sạn lùi ngày hóa đơn 45 ngày để quá hạn; tạp hóa thu tiền ngay")


def ban_sao(args, chon, tai_khoan, pw_admin, hom_nay):
    master = mat_khau_master()
    goc = JsonRpc(args.url, None)
    if DB_SAO in goc.call("db", "list"):
        goc.call("db", "drop", master, DB_SAO)
    print(f"\nNhân bản {args.db} → {DB_SAO} ...")
    goc.call("db", "duplicate_database", master, args.db, DB_SAO)
    NHAN["db"] = DB_SAO + " (bản sao)"
    try:
        rpc = JsonRpc(args.url, DB_SAO)
        ad = Phien(rpc, args.admin, pw_admin)
        chuan_bi(ad, chon, hom_nay)
        phien = {k: Phien(rpc, login, pw) for k, (_, login, pw) in tai_khoan.items()}
        a2 = argparse.Namespace(**{**vars(args), "db": DB_SAO})
        tham_do(ad, rpc, a2, chon, phien, tai_khoan, pw_admin, hom_nay)
    finally:
        if args.keep:
            print(f"Giữ {DB_SAO} (--keep)")
        else:
            goc.call("db", "drop", master, DB_SAO)
            print(f"Đã xóa {DB_SAO}")
        NHAN["db"] = args.db


if __name__ == "__main__":
    main()
