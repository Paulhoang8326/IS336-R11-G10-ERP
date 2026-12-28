"""Trang quét kho cho điện thoại: /scan, và API JSON dưới /scan/api/.

Server chỉ điều khiển các màn hình quét của stock_barcodes (OCA) theo đúng cách app Barcodes làm: ghi mã vào ô
barcode rồi gọi dummy_on_barcode_scanned, Confirm, Validate. Thứ tự quét, kiểm tra ô, sản phẩm, lô (Wrong lot...) là
của stock_barcodes theo cấu hình scripts/setup_barcode.py; lô còn đủ hạn là của pl_fefo_pick. Module này gom các bước lại cho màn hình điện thoại, dịch thông báo, và thêm hai
việc: phiếu xuất soạn xong thì ghi "đã soạn" chứ không Validate (models/stock_picking.py), phiếu nhập phải nhập hạn
dùng của lô mới (services/han_dung.py). Phiếu nhập còn hiện ô kệ gợi ý theo quy tắc cất hàng, quét ô khác thì báo
(services/o_goi_y.py).
"""

import datetime as dt
import json
import os
import re

import pytz

from odoo import fields, http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request

from odoo.addons.web.controllers.home import Home

from ..services import han_dung as hd
from ..services import o_goi_y as og
from ..models.stock_picking import PICKED_STATES

W_PHIEU = "wiz.stock.barcodes.read.picking"
W_KIEM_KE = "wiz.stock.barcodes.read.inventory"
NHOM = "pl_scan_mobile.group_may_quet"
THU_MUC_STATIC = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "src")
# Loại phiếu trên trang > trường loại thao tác của kho.
LOAI = {"nhap": "in_type_id", "xuat": "out_type_id"}

# field_name của tùy chọn quét > tên gọi trên màn hình.
NHAN = {
    "location_id": "ô kệ",
    "location_dest_id": "ô kệ cất hàng",
    "product_id": "sản phẩm",
    "packaging_id": "thùng",
    "lot_id": "số lô",
    "lot_name": "số lô",
    "package_id": "kiện",
    "result_package_id": "kiện",
}
# Ô đang chờ quét > ô gợi ý của chế độ có hướng dẫn (phiếu xuất: dòng FEFO đã giữ).
GOI_Y = {"location_id": "guided_location_id", "product_id": "guided_product_id", "lot_id": "guided_lot_id"}
# Trạng thái soạn của phiếu xuất trong danh sách.
SOAN = {"picking": "Đang soạn", "short": "Soạn thiếu"}
# Thông báo của stock_barcodes > tiếng Việt. Câu dài đứng trước câu ngắn trùng đầu.
DICH = [
    ("Barcode not found with this screen values", "Mã không đúng bước đang quét"),
    ("Barcode not found or field already filled", "Mã không đúng bước đang quét"),
    ("Wrong location dest", "Sai ô cất hàng"),
    ("Wrong location", "Sai ô kệ"),
    ("Wrong product", "Sai sản phẩm"),
    ("Wrong lot", "Sai lô"),
    ("Product not demanded", "Phiếu không cần sản phẩm này"),
    ("More than one product found", "Mã trùng nhiều sản phẩm"),
    ("Quantities scanned are higher than necessary", "Đã đủ số lượng cần, có thể máy khác đã lấy"),
    ("The quantity is huge", "Số lượng quá lớn"),
    ("S/N already created", "Số lô đã có"),
    ("Review and confirm", "Nhập số lượng rồi xác nhận"),
    ("Waiting quantities", "Nhập số lượng"),
    ("Waiting lot", "Chờ quét lô"),
    ("Waiting product", "Chờ quét sản phẩm"),
    ("Waiting location", "Chờ quét ô kệ"),
    ("OK", "Đúng"),
]


def dich(thong_bao):
    """'<mã> (<câu>)' của stock_barcodes > '<mã>: <câu tiếng Việt>'."""
    if not thong_bao:
        return ""
    m = re.match(r"^(.*) \((.*)\)$", thong_bao)
    ma, cau = (m.group(1), m.group(2)) if m else ("", thong_bao)
    for goc, viet in DICH:
        if cau.startswith(goc):
            cau = viet + cau[len(goc):]
            break
    return f"{ma}: {cau}" if ma else cau


def so(x):
    return int(x) if float(x).is_integer() else round(x, 3)


def ten_sp(sp):
    return f"[{sp.default_code}] {sp.name}" if sp.default_code else sp.name


class LoiQuet(Exception):
    """Lỗi trả về màn hình (không phải lỗi hệ thống)."""


class HomeMayQuet(Home):
    def _login_redirect(self, uid, redirect=None):
        # Tài khoản máy quét: đăng nhập xong luôn vào trang quét. Mở từ trang chủ thì redirect là "/odoo?db=..." nên
        # không so khớp theo từng địa chỉ, chỉ giữ redirect đã trỏ vào /scan.
        if not (redirect or "").startswith("/scan") and request.env["res.users"].sudo().browse(uid).has_group(NHOM):
            return "/scan"
        return super()._login_redirect(uid, redirect=redirect)


class ScanMobile(http.Controller):
    # ------------------------------------------------------------------ trang

    @http.route("/scan", type="http", auth="user")
    def trang(self, **kw):
        # Odoo cho trình duyệt giữ file static cả tuần: thêm ?v=<giờ sửa file> để điện thoại tải bản mới khi sửa.
        phien_ban = max(int(os.path.getmtime(os.path.join(THU_MUC_STATIC, f))) for f in ("scan.js", "scan.css"))
        return request.render("pl_scan_mobile.trang_quet", {"cong_ty": request.env.company.name, "phien_ban": phien_ban})

    @http.route("/scan/manifest.webmanifest", type="http", auth="public")
    def manifest(self, **kw):
        icon = "/pl_scan_mobile/static/description/icon.png"
        data = {
            "name": "Quét kho",
            "short_name": "Quét kho",
            "start_url": "/scan",
            "scope": "/",
            "display": "standalone",
            "background_color": "#000000",
            "theme_color": "#000000",
            "icons": [{"src": icon, "sizes": "512x512", "type": "image/png"}],
        }
        return request.make_response(json.dumps(data), [("Content-Type", "application/manifest+json")])

    # ------------------------------------------------------------------ API

    def _lam(self, ham, *args):
        """Chạy một thao tác trong savepoint: lỗi nghiệp vụ trả về {"loi": ...}, không ghi dở dang."""
        try:
            with request.env.cr.savepoint():
                return ham(*args)
        except LoiQuet as e:
            return {"loi": str(e)}
        except (UserError, ValidationError, AccessError) as e:
            return {"loi": e.args[0] if e.args else str(e)}

    @http.route("/scan/api/tong_quan", type="json", auth="user")
    def tong_quan(self):
        P = request.env["stock.picking"]
        loai = self._loai_ids()
        return {
            "cong_ty": request.env.company.name,
            "nguoi_dung": request.env.user.name,
            **{k: P.search_count(self._cho_lam(v)) for k, v in loai.items()},
        }

    @http.route("/scan/api/danh_sach", type="json", auth="user")
    def danh_sach(self, loai):
        if loai not in LOAI:
            return {"loi": f"Không có loại phiếu {loai}"}
        phieu = request.env["stock.picking"].search(
            self._cho_lam(self._loai_ids()[loai]),
            order="scheduled_date, id",
            limit=100,
        )
        return [
            {
                "id": p.id,
                "ten": p.name,
                "doi_tac": p.partner_id.display_name or "",
                "nguon": p.origin or "",
                "ngay": self._gio(p.scheduled_date).strftime("%d/%m %H:%M"),
                "so_sp": len(p.move_ids.product_id),
                "soan": SOAN.get(p.pl_pick_state, ""),
                "thieu": p.pl_pick_state == "short",
            }
            for p in phieu
        ]

    @http.route("/scan/api/mo_phieu", type="json", auth="user")
    def mo_phieu(self, picking_id=None, ma=None):
        return self._lam(self._mo_phieu, picking_id, ma)

    @http.route("/scan/api/quet", type="json", auth="user")
    def quet(self, man_hinh, ma):
        return self._lam(self._quet, man_hinh, ma)

    @http.route("/scan/api/so_luong", type="json", auth="user")
    def so_luong(self, man_hinh, so_luong, han_dung=None, dong_y_han=False):
        return self._lam(self._so_luong, man_hinh, so_luong, han_dung, dong_y_han)

    @http.route("/scan/api/lam_lai", type="json", auth="user")
    def lam_lai(self, man_hinh):
        return self._lam(self._lam_lai, man_hinh)

    @http.route("/scan/api/hoan_tat", type="json", auth="user")
    def hoan_tat(self, man_hinh, phieu_bo_sung=None, soan_thieu=False):
        return self._lam(self._hoan_tat, man_hinh, phieu_bo_sung, soan_thieu)

    @http.route("/scan/api/mo_kiem_ke", type="json", auth="user")
    def mo_kiem_ke(self):
        return self._lam(self._mo_kiem_ke)

    # ------------------------------------------------------------------ mở màn hình quét

    def _loai_ids(self):
        kho = request.env["stock.warehouse"].search([], limit=1)
        if not kho:
            raise LoiQuet("Chưa có kho")
        return {k: kho[f].id for k, f in LOAI.items()}

    def _cho_lam(self, loai_id):
        """Phiếu còn việc cho kho: Ready và chưa soạn đủ. Phiếu soạn thiếu vẫn hiện để lấy tiếp khi có hàng."""
        return [("picking_type_id", "=", loai_id), ("state", "=", "assigned"), ("pl_pick_state", "!=", "picked")]

    def _mo_phieu(self, picking_id, ma):
        P = request.env["stock.picking"]
        loai = self._loai_ids()
        if ma:
            p = P.search([("name", "=", ma.strip()), ("picking_type_id", "in", list(loai.values()))], limit=1)
            if not p:
                raise LoiQuet(f"{ma}: không phải mã phiếu nhập hay phiếu xuất")
        else:
            p = P.browse(int(picking_id or 0)).exists()
            if not p or p.picking_type_id.id not in loai.values():
                raise LoiQuet("Không có phiếu này")
        if p.state == "done":
            raise LoiQuet(f"{p.name} đã hoàn tất")
        if p.state == "cancel":
            raise LoiQuet(f"{p.name} đã hủy")
        if p.state != "assigned":
            raise LoiQuet(f"{p.name} chưa sẵn sàng: chưa giữ đủ hàng")
        if p.pl_pick_state == "picked":
            raise LoiQuet(f"{p.name} đã soạn xong, chờ giao. Cần soạn lại thì bấm Pick Again trên Odoo")
        dang_do = p.pl_pick_state == "picking"
        if p.pl_pick_state == "short":
            p._pl_reopen_picking()
        action = p.action_barcode_scan()
        kq = self._man_hinh_phieu(request.env[W_PHIEU].browse(action["res_id"]))
        if dang_do:
            kq["thong_bao"] = {
                "loai": "luu_y",
                "noi_dung": f"{p.name} đang soạn dở. Nếu máy khác đang soạn phiếu này thì quay lại, chọn phiếu khác",
            }
        return kq

    def _mo_kiem_ke(self):
        action = request.env.ref("stock_barcodes.stock_barcodes_action_inventory").open_action()
        return self._man_hinh_kiem_ke(request.env[W_KIEM_KE].browse(action["res_id"]))

    def _lay(self, man_hinh):
        """Màn hình quét đang làm. Màn hình là bản ghi tạm, Odoo dọn sau khoảng 1 giờ: mất thì mở lại."""
        loai, wid = man_hinh.get("loai"), int(man_hinh.get("id") or 0)
        if loai == "kiem_ke":
            w = request.env[W_KIEM_KE].browse(wid).exists()
            if not w:
                action = request.env.ref("stock_barcodes.stock_barcodes_action_inventory").open_action()
                w = request.env[W_KIEM_KE].browse(action["res_id"])
            return w
        w = request.env[W_PHIEU].browse(wid).exists()
        p = w.picking_id or request.env["stock.picking"].browse(int(man_hinh.get("picking_id") or 0)).exists()
        self._con_lam_duoc(p)
        if not w:
            if not p or p.state != "assigned":
                raise LoiQuet("Phiếu không còn mở được, chọn lại phiếu")
            w = request.env[W_PHIEU].browse(p.action_barcode_scan()["res_id"])
        return w

    def _con_lam_duoc(self, p):
        """Hai máy mở cùng phiếu: máy kia xong trước thì màn hình cũ này không được quét tiếp, cũng không được báo xong.

        Ghi khống một lần vào phiếu để các thao tác trên cùng phiếu chạy lần lượt: hai máy bấm cùng lúc thì Odoo tự chạy
        lại thao tác đến sau, lúc đó đọc được việc máy trước đã làm.
        """
        if not p:
            return
        request.env.cr.execute("UPDATE stock_picking SET id = id WHERE id = %s", [p.id])
        if p.state == "done":
            raise LoiQuet(f"{p.name} đã được hoàn tất trên máy khác. Quay lại danh sách, chọn phiếu khác")
        if p.state == "cancel":
            raise LoiQuet(f"{p.name} đã hủy. Quay lại danh sách, chọn phiếu khác")
        if p.pl_pick_state in PICKED_STATES:
            luc = f" lúc {self._gio(p.pl_pick_date):%H:%M}" if p.pl_pick_date else ""
            raise LoiQuet(f"{p.name} đã được soạn xong trên máy khác{luc}. Quay lại danh sách, chọn phiếu khác")

    def _tra_ve(self, w):
        return self._man_hinh_kiem_ke(w) if w._name == W_KIEM_KE else self._man_hinh_phieu(w)

    # ------------------------------------------------------------------ thao tác

    def _quet(self, man_hinh, ma):
        ma = (ma or "").strip()
        if not ma:
            raise LoiQuet("Mã trống")
        w = self._lay(man_hinh)
        w.write({"barcode": ma})
        w.dummy_on_barcode_scanned()
        tu_choi = w.message_type in ("not_found", "more_match")
        if w.message_type == "more_match" and "(Wrong lot" in (w.message or ""):
            # stock_barcodes giữ lô sai trên màn hình, làm câu nhắc quay về bước ô kệ. Bỏ lô sai: nhắc quét lại số lô.
            w.lot_id = False
        kq = self._xong_neu_du(w)
        if not tu_choi and "thong_bao" in kq:
            # Quét đúng: stock_barcodes chuyển sang câu nhắc bước sau, báo "đúng" để máy nháy xanh.
            khac = kq.get("khac_o")
            kq["thong_bao"] = {"loai": "luu_y", "noi_dung": khac} if khac else {"loai": "ok", "noi_dung": f"{ma}: đúng"}
        return kq

    def _so_luong(self, man_hinh, so_luong, han_dung=None, dong_y_han=False):
        try:
            sl = float(so_luong)
        except (TypeError, ValueError):
            raise LoiQuet("Số lượng không hợp lệ") from None
        if sl < 0:
            raise LoiQuet("Số lượng không được âm")
        w = self._lay(man_hinh)
        lo_moi = han = None
        if w._name == W_PHIEU and w.picking_id.picking_type_code == "incoming" and sl:
            han, hoi = self._xet_han(w, han_dung, dong_y_han)
            if hoi:
                kq = self._man_hinh_phieu(w)
                kq["hoi_han"] = dict(hoi, so_luong=so(sl), han_dung=han_dung or "")
                return kq
            lo_moi = not w.lot_id and w.lot_name
        w.write({"product_qty": sl})
        p = w.picking_id if w._name == W_PHIEU else None
        if w.action_confirm() is False:
            raise LoiQuet(dich(w.message) or "Chưa quét đủ, chưa ghi được")
        if lo_moi and han:
            # Lô được tạo khi hoàn tất phiếu, lấy hạn từ dòng phiếu (product_expiry, _prepare_new_lot_vals).
            p.move_line_ids.filtered(lambda ml: ml.lot_name == lo_moi and ml.qty_picked).write({"expiration_date": han})
        return self._xong_neu_du(w, da_ghi=True)

    def _lam_lai(self, man_hinh):
        w = self._lay(man_hinh)
        w.action_clean_values()
        if w._name == W_PHIEU:
            w.determine_todo_action()
        return self._tra_ve(w)

    def _xong_neu_du(self, w, da_ghi=False):
        """Phiếu đã lấy, nhận đủ mọi dòng thì hoàn tất luôn, không cần bấm. Phiếu xuất: hoàn tất là "đã soạn"."""
        if w._name == W_PHIEU:
            p = w.picking_id
            if p._pl_is_fully_picked():
                return self._hoan_tat({"loai": "phieu", "id": w.id}, None)
            if p.picking_type_code == "outgoing" and not p.pl_pick_state and any(p.move_line_ids.mapped("qty_picked")):
                p.pl_pick_state = "picking"
        kq = self._tra_ve(w)
        if da_ghi:
            kq["thong_bao"] = {"loai": "ok", "noi_dung": "Đã ghi"}
        return kq

    def _hoan_tat(self, man_hinh, phieu_bo_sung, soan_thieu=False):
        w = self._lay(man_hinh)
        p = w.picking_id
        if not any(ml.qty_picked for ml in p.move_line_ids):
            raise LoiQuet("Chưa quét được dòng nào")
        if p.picking_type_code == "outgoing":
            # Chỉ ghi đã soạn. Tồn kho và số đã giao đổi khi điều phối Validate, sau khi khách nhận hàng.
            du = p._pl_is_fully_picked()
            if not du and not soan_thieu:
                kq = self._man_hinh_phieu(w)
                kq["hoi_soan_thieu"] = True
                return kq
            p._pl_finish_picking()
            return {"xong": p.name, "da_soan": True, "thieu": not du, "bo_sung": ""}
        res = w.action_validate_picking()
        if isinstance(res, dict) and res.get("res_model") == "stock.backorder.confirmation" and p.state != "done":
            if phieu_bo_sung is None:
                kq = self._man_hinh_phieu(w)
                kq["hoi_bo_sung"] = True
                return kq
            ctx = dict(res.get("context") or {}, stock_barcodes_read_picking_id=w.id)
            bo = request.env["stock.backorder.confirmation"].with_context(**ctx).create({})
            (bo.process if phieu_bo_sung else bo.process_cancel_backorder)()
        elif isinstance(res, dict) and res.get("res_model") and p.state != "done":
            raise LoiQuet(f"{p.name} cần xác nhận thêm trên Odoo ({res.get('name') or res['res_model']})")
        if p.state != "done":
            raise LoiQuet(f"{p.name} chưa hoàn tất được")
        bo_sung = p.backorder_ids.filtered(lambda b: b.state not in ("done", "cancel"))
        return {"xong": p.name, "bo_sung": bo_sung[:1].name or ""}

    # ------------------------------------------------------------------ hạn dùng khi nhận hàng

    def _mui_gio(self):
        return pytz.timezone(request.env.user.tz or "Asia/Ho_Chi_Minh")

    def _gio(self, luc):
        """Datetime UTC của Odoo > giờ địa phương. Tài khoản máy quét thường không khai múi giờ."""
        return pytz.utc.localize(luc).astimezone(self._mui_gio())

    def _ngay(self, luc):
        """Datetime UTC của Odoo > ngày theo giờ địa phương."""
        return self._gio(luc).date()

    def _han_da_khai(self, w):
        """Hạn đang lưu của lô vừa quét: của lô đã có, hoặc đã nhập ở lần nhận trước trên cùng phiếu. Không có thì None."""
        if w.lot_id:
            return w.lot_id.expiration_date
        dong = w.picking_id.move_line_ids.filtered(
            lambda ml: w.lot_name and ml.lot_name == w.lot_name and ml.product_id == w.product_id and ml.qty_picked
        )
        return dong[:1].expiration_date

    def _xet_han(self, w, chuoi, dong_y):
        """Hạn dùng để ghi cho lô (UTC), và câu hỏi lại nếu cần người nhận xác nhận. Trả (hạn, câu hỏi)."""
        sp = w.product_id
        if not sp.use_expiration_date or not (w.lot_id or w.lot_name):
            return None, None
        ten_lo = w.lot_id.name or w.lot_name
        da_co = self._han_da_khai(w)
        nhap = hd.doc_ngay(chuoi)
        if chuoi and not nhap:
            raise LoiQuet("Hạn dùng không hợp lệ")
        if da_co:
            ngay = self._ngay(da_co)
            if nhap and nhap != ngay:
                raise LoiQuet(f"Lô {ten_lo} đang lưu HSD {ngay:%d/%m/%Y}, không ghi đè. Bao bì khác thì báo quản lý kho sửa trên Odoo")
        else:
            if not nhap:
                raise LoiQuet(f"Lô {ten_lo} chưa có hạn dùng: nhập HSD in trên bao bì")
            ngay = nhap
        hom_nay = self._ngay(fields.Datetime.now())
        tong = sp.product_tmpl_id.expiration_time
        kq, pct = hd.xet(ngay, hom_nay, tong), hd.con_lai_pct(ngay, hom_nay, tong)
        if kq == "het_han":
            raise LoiQuet(f"Lô {ten_lo} hết hạn {ngay:%d/%m/%Y}, không nhận")
        if kq != "dat":
            cau = (
                f"Lô {ten_lo} chỉ còn {pct:.0f}% hạn dùng (HSD {ngay:%d/%m/%Y}), dưới mức nhận {hd.MUC_NHAN_PCT}%"
                if kq == "thap"
                else f"HSD {ngay:%d/%m/%Y} dài hơn hạn dùng của sản phẩm ({pct:.0f}%). Kiểm lại ngày trên bao bì"
            )
            if not dong_y:
                return None, {"loai": kq, "noi_dung": cau}
            w.picking_id.message_post(body=f"{cau}. {request.env.user.name} vẫn nhận.")
        dau_ngay = self._mui_gio().localize(dt.datetime.combine(ngay, dt.time.min))
        return dau_ngay.astimezone(pytz.utc).replace(tzinfo=None), None

    def _o_han(self, w):
        """Ô hạn dùng trên màn hình nhập số lượng của phiếu nhập: phải nhập, hay chỉ hiện hạn đang lưu."""
        sp = w.product_id
        if not sp.use_expiration_date or not (w.lot_id or w.lot_name):
            return None
        da_co = self._han_da_khai(w)
        if not da_co:
            return {"nhap": True}
        ngay = self._ngay(da_co)
        pct = hd.con_lai_pct(ngay, self._ngay(fields.Datetime.now()), sp.product_tmpl_id.expiration_time)
        return {
            "nhap": False,
            "ngay": f"{ngay:%d/%m/%Y}",
            "pct": None if pct is None else round(pct),
            "thap": pct is not None and pct < hd.MUC_NHAN_PCT,
        }

    # ------------------------------------------------------------------ ô kệ gợi ý khi nhận hàng

    def _o_goi_y(self, move):
        """Ô cất hàng gợi ý cho phần còn phải nhận của dòng: ô putaway Odoo đã ghi trên phiếu, không có thì hỏi lại quy
        tắc cất hàng. Quy tắc chỉ ra vị trí chung của phiếu (chưa tới ô) thì coi như không có gợi ý."""
        chung = move.picking_id.location_dest_id
        o = move.move_line_ids.filtered(lambda ml: not ml.qty_picked).location_dest_id[:1]
        if not o or o == chung:
            con = max(move.product_qty - sum(move.move_line_ids.mapped("qty_picked")), 0)
            o = chung._get_putaway_strategy(move.product_id, quantity=con, packaging=move.product_packaging_id)
        return o if o != chung else o.browse()

    # ------------------------------------------------------------------ trạng thái màn hình

    def _buoc(self, w, ten_so_luong):
        """Câu nhắc bước tiếp theo: ô chờ quét đầu tiên theo thứ tự tùy chọn, hết thì nhập số lượng."""
        tuy_chon = w.option_group_id.option_ids.sorted(lambda o: (o.step, o.sequence, o.id))
        cho = None
        for o in tuy_chon.filtered(lambda o: o.required and o.to_scan):
            f = o.field_name
            if f in ("lot_id", "lot_name"):
                if w.lot_id or w.lot_name or (w.product_id and w.product_id.tracking == "none"):
                    continue
            elif w[f]:
                continue
            cho = o.step
            break
        if cho is None:
            if w.is_manual_qty or w.is_manual_confirm:
                return {"nhap_so_luong": True, "cau": f"Nhập {ten_so_luong}", "can": ""}
            cho = tuy_chon.filtered("to_scan")[:1].step
        cac = tuy_chon.filtered(lambda o: o.step == cho and o.to_scan)
        nhan = list(dict.fromkeys(NHAN.get(o.field_name, o.name) for o in cac))
        can = ""
        for o in cac:
            goi_y = GOI_Y.get(o.field_name)
            if goi_y and goi_y in w and w[goi_y]:
                g = w[goi_y]
                can = ten_sp(g) if g._name == "product.product" else g.name
                break
        return {"nhap_so_luong": False, "cau": "Quét " + " hoặc ".join(nhan), "can": can}

    def _dang_quet(self, w):
        sp = w.product_id
        return {
            "o": w.location_id.name or "",
            "o_dich": w.location_dest_id.name or "",
            "sp": ten_sp(sp) if sp else "",
            "lo": w.lot_id.name or w.lot_name or "",
            "dvt": (w.product_uom_id or sp.uom_id).name or "",
            "thung": [{"ten": pk.name, "sl": so(pk.qty)} for pk in sp.packaging_ids if pk.qty > 1][:3],
        }

    def _thong_bao(self, w):
        loai = {"not_found": "loi", "more_match": "loi", "success": "ok"}.get(w.message_type, "info")
        return {"loai": loai, "noi_dung": dich(w.message) if loai != "info" else ""}

    def _man_hinh_phieu(self, w):
        p = w.picking_id
        nhap = p.picking_type_code == "incoming"
        dong, goi_y = [], []
        for move in p.move_ids.filtered(lambda m: m.state != "cancel").sorted(lambda m: (m.sequence, m.id)):
            chi_tiet, lay = [], 0.0
            for ml in move.move_line_ids:
                lay += ml.product_uom_id._compute_quantity(ml.qty_picked, move.product_uom)
                o = ml.location_dest_id if nhap else ml.location_id
                chi_tiet.append(
                    {
                        "o": o.name,
                        "lo": ml.lot_id.name or ml.lot_name or "",
                        "sl": so(ml.qty_picked if nhap else ml.quantity),
                        "xong": bool(ml.qty_picked),
                    }
                )
            if nhap:
                chi_tiet = [c for c in chi_tiet if c["xong"]]
            o = self._o_goi_y(move) if nhap and lay < move.product_uom_qty else None
            if o:
                goi_y.append((move.product_id.id, o.id, o.name))
            dong.append(
                {
                    "sp": ten_sp(move.product_id),
                    "o_goi_y": o.name if o else "",
                    "can": so(move.product_uom_qty),
                    "da": so(lay),
                    "dvt": move.product_uom.name,
                    "chi_tiet": chi_tiet,
                }
            )
        buoc = self._buoc(w, "số lượng nhận" if nhap else "số lượng lấy")
        if nhap and not w.location_dest_id:
            buoc.update(can=og.ten_cac_o(goi_y), nhan_can="Ô gợi ý")
        goi_y_sl = ""
        if buoc["nhap_so_luong"] and w.product_id:
            con = w.total_product_uom_qty - w.total_product_qty_done
            goi_y_sl = so(con) if con > 0 else ""
        return {
            "man_hinh": {"loai": "phieu", "id": w.id, "picking_id": p.id},
            "phieu": {
                "ten": p.name,
                "loai": "nhap" if nhap else "xuat",
                "doi_tac": p.partner_id.display_name or "",
                "nguon": p.origin or "",
            },
            "buoc": buoc,
            "khac_o": og.khac_goi_y(w.location_dest_id.id, w.location_dest_id.name, w.product_id.id, goi_y) if nhap else "",
            "goi_y_sl": goi_y_sl,
            "han": self._o_han(w) if nhap and buoc["nhap_so_luong"] else None,
            "dang_quet": self._dang_quet(w),
            "thong_bao": self._thong_bao(w),
            "dong": dong,
            "da_lay": any(ml.qty_picked for ml in p.move_line_ids),
        }

    def _man_hinh_kiem_ke(self, w):
        da_dem = [
            {
                "o": q.location_id.name,
                "sp": ten_sp(q.product_id),
                "lo": q.lot_id.name or "",
                "dem": so(q.inventory_quantity),
                "dvt": q.product_uom_id.name,
            }
            for q in w.inventory_quant_ids  # mới đếm đứng đầu
        ]
        return {
            "man_hinh": {"loai": "kiem_ke", "id": w.id},
            "buoc": self._buoc(w, "số đếm"),
            "goi_y_sl": "",
            "dang_quet": self._dang_quet(w),
            "thong_bao": self._thong_bao(w),
            "da_dem": da_dem,
        }
