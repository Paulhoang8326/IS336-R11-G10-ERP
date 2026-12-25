"""Mở báo cáo OCA (account_financial_report) như người dùng thật: đăng nhập web, tạo wizard, lấy HTML.

Báo cáo của OCA tính số liệu lúc render (/report/html/...), không có hàm công khai qua XML-RPC, nên phải đi qua
phiên web của đúng người dùng. Nhờ vậy kiểm luôn quyền: người không có quyền xem báo cáo thì lỗi ở bước tạo
wizard hoặc render.
"""

import html
import http.cookiejar
import json
import re
import urllib.parse
import urllib.request

REPORT_TUOI_NO = "account_financial_report.aged_partner_balance"


class LoiWeb(Exception):
    pass


class PhienWeb:
    def __init__(self, url, db, login, password):
        self.url = url.rstrip("/")
        self.mo = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        kq = self._json("/web/session/authenticate", {"db": db, "login": login, "password": password})
        if not kq.get("uid"):
            raise LoiWeb(f"{login} không đăng nhập được")
        self.uid = kq["uid"]

    def _json(self, duong, params):
        req = urllib.request.Request(self.url + duong, json.dumps(
            {"jsonrpc": "2.0", "method": "call", "params": params}).encode(), {"Content-Type": "application/json"})
        with self.mo.open(req, timeout=120) as r:
            kq = json.loads(r.read())
        if "error" in kq:
            d = kq["error"].get("data", {})
            raise LoiWeb(f"{d.get('name', '')}: {d.get('message', kq['error'].get('message'))}")
        return kq["result"]

    def goi(self, model, method, *args, **kw):
        return self._json("/web/dataset/call_kw", {"model": model, "method": method, "args": list(args), "kwargs": kw})

    def get(self, duong):
        with self.mo.open(self.url + duong, timeout=300) as r:
            return r.read().decode("utf-8", "replace")


def tuoi_no_html(phien, ngay):
    """HTML báo cáo Aged Partner Balance tại ngày `ngay` (date), chỉ tài khoản phải thu, bút toán đã post."""
    tk = phien.goi("account.account", "search", [("account_type", "=", "asset_receivable")])
    wiz = phien.goi("aged.partner.balance.report.wizard", "create", {
        "date_at": ngay.isoformat(), "target_move": "posted", "receivable_accounts_only": True,
        "account_ids": [(6, 0, tk)]})
    act = phien.goi("aged.partner.balance.report.wizard", "button_export_html", [wiz])
    # Công ty chưa chọn mẫu in thì Odoo mở hộp "Configure your document layout" trước, report nằm trong context.
    act = (act.get("context") or {}).get("report_action") or act
    q = urllib.parse.urlencode({"options": json.dumps(act.get("data") or {})})
    return phien.get(f"/report/html/{act['report_name']}/{wiz}?{q}")


def chu(html_bao_cao):
    """Chữ trong HTML, gộp khoảng trắng, để tìm tên khách và số tiền."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html_bao_cao)))
