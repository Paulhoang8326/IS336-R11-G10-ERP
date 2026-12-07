#!/usr/bin/env python3
"""Sinh bộ dữ liệu demo từ danh mục sản phẩm có sẵn.

Đọc seed/danh_muc/, ghi seed/demo/. Mọi ngày (ngày đơn, ngày sản xuất, hạn dùng)
tính theo --ngay-moc, mặc định là hôm nay. Cùng --seed, cùng --ngay-moc (và cùng
tham số) thì ra các file giống hệt nhau trên mọi máy. Xem docs/seed.md.

    python scripts/gen_seed.py
    python scripts/gen_seed.py --ngay-moc 2026-11-02
    python scripts/gen_seed.py --seed 7 --ngay-moc 2026-11-02 --so-don 100
    python scripts/gen_seed.py --nhom "Minimart.giam=4" --xe 1500,1500,2500,2500,2500
"""

import argparse
import csv
import datetime as dt
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

NHOM_KHACH = ["Tạp hóa", "Minimart", "Quán ăn", "Khách sạn", "Căn tin KCN"]

# Thông số theo nhóm khách, đổi bằng --nhom "Nhóm.khóa=giá trị".
# Một số: "15"; khoảng: "2-5"; các lựa chọn: "0|7". Tiền tính bằng đồng.
#   ty_le     tỉ lệ số khách (%)
#   han_tt    hạn thanh toán (ngày), chọn ngẫu nhiên trong các giá trị
#   han_muc   hạn mức nợ min-max, chỉ đặt khi hạn thanh toán > 0
#   hsd       hạn dùng còn lại tối thiểu khi giao (%), 0 = để trống (không yêu cầu)
#   so_dong   số dòng mỗi đơn min-max
#   so_thung  số thùng mỗi dòng min-max
#   ty_le_le  tỉ lệ dòng mua lẻ (%)
#   giam      mức giảm giá trong bảng giá (%), 0 = không có dòng giá riêng
#   thung_gia số thùng tối thiểu để được giá giảm
THONG_SO_NHOM = {
    "Tạp hóa": dict(ty_le=(60,), han_tt=(0, 7), han_muc=(5_000_000, 20_000_000), hsd=(30,),
                    so_dong=(2, 5), so_thung=(1, 3), ty_le_le=(25,), giam=(0,), thung_gia=(0,)),
    "Minimart": dict(ty_le=(20,), han_tt=(15,), han_muc=(30_000_000, 80_000_000), hsd=(50,),
                     so_dong=(5, 10), so_thung=(2, 5), ty_le_le=(0,), giam=(3,), thung_gia=(0,)),
    "Quán ăn": dict(ty_le=(10,), han_tt=(0, 7), han_muc=(5_000_000, 15_000_000), hsd=(30,),
                    so_dong=(2, 4), so_thung=(1, 3), ty_le_le=(25,), giam=(0,), thung_gia=(0,)),
    "Khách sạn": dict(ty_le=(5,), han_tt=(30,), han_muc=(50_000_000, 150_000_000), hsd=(60,),
                      so_dong=(3, 6), so_thung=(1, 4), ty_le_le=(0,), giam=(5,), thung_gia=(1,)),
    "Căn tin KCN": dict(ty_le=(5,), han_tt=(30,), han_muc=(50_000_000, 200_000_000), hsd=(60,),
                        so_dong=(4, 8), so_thung=(3, 8), ty_le_le=(0,), giam=(7,), thung_gia=(5,)),
}

# Khách sạn và căn tin KCN chỉ được giảm giá cho nước; minimart giảm mọi mã.
NHOM_NUOC = ("Nước giải khát", "Nước suối")
PHAM_VI_GIAM = {"Khách sạn": NHOM_NUOC, "Căn tin KCN": NHOM_NUOC}

# Quán ăn và căn tin không mua hàng chăm sóc cá nhân.
HANG_CA_NHAN = ("Bao cao su", "Chăm sóc da", "Chăm sóc răng miệng", "Dao cạo", "Dầu gội, sữa tắm",
                "Khử mùi, tạo kiểu tóc", "Pin", "Xịt phòng, sáp thơm")
KHONG_MUA = {"Quán ăn": HANG_CA_NHAN, "Căn tin KCN": HANG_CA_NHAN}

# Một kho duy nhất, cũng là điểm xuất phát của mọi xe. Mỗi nhãn một dãy kệ trong kho.
KHO = dict(ma_kho="PL", ten="Kho Phan Lâm", dia_chi="Nguyễn Văn Cừ nối dài", thanh_pho="Cần Thơ",
           vi_do="10.0274244", kinh_do="105.7466991")

# Ô kệ: mã dãy-kệ-tầng, vd A-01-1. Tổng số kệ chia cho các dãy theo số mã của nhãn.
# Kệ đánh số theo chiều đi lấy hàng (dãy chẵn bắt đầu từ cuối dãy), nên sắp theo tên là đi theo đường chữ S.
SO_KE = 60
SO_TANG = 4
HANG_NANG = ("Dầu ăn", "Nước giải khát", "Nước suối")

# Tồn đầu ngày: các lô thường đủ cho mọi đơn, dư thêm vài thùng mỗi mã. Mỗi mã 2 hoặc 3 lô thường,
# phần hạn dùng còn lại của từng lô theo các khoảng dưới đây, lô cũ trước. Lô cũ nhất còn ít nhất 36%,
# trên mức thấp nhất của khách (30%) nên lô thường nào cũng giao được cho tạp hóa, quán ăn. Lô mới nhất
# còn ít nhất 70%, đạt mọi mức khách. Đủ hàng tính riêng cho từng mức: mỗi đơn lấy được đủ từ các lô
# đạt mức của khách đó (xem du_theo_muc).
DU_TON_THUNG = (3, 12)
CON_HAN_LO = {2: ((0.36, 0.60), (0.70, 0.95)), 3: ((0.36, 0.48), (0.52, 0.70), (0.75, 0.95))}
# Giờ giao trong ngày mốc (giờ Việt Nam). Hạn dùng của lô là 00:00 ngày hết hạn, nên lô hết hạn đúng
# ngày tối thiểu đã quá hạn lúc giao: lô đạt mức p% khi còn ít nhất ceil(p% × hạn dùng) + 1 ngày.
GIO_GIAO = 8
# Lô thêm, không tính vào phần đủ cho đơn: cận date (còn 5-30 ngày) và đã hết hạn 3-30 ngày.
SO_LO_CAN_DATE = 5
SO_LO_HET_HAN = 2
CAN_DATE_NGAY = 30
THUNG_LO_THEM = (1, 3)
# Một mã của nhãn này (mã có hạn dùng dài nhất) có đúng 3 lô, hết hạn sau ngày mốc 7, 11 và 17 tháng
# (tháng = 30 ngày). Với hạn dùng 18 tháng là còn khoảng 39%, 61%, 94%: tạp hóa, quán ăn (≥ 30%) lấy lô
# gần nhất, minimart (≥ 50%), khách sạn, căn tin (≥ 60%) phải lấy lô thứ hai.
NCC_3_LO = "NCC02"
THANG_3_LO = (7, 11, 17)

# Quy tắc tồn Min/Max (reorder_rules.csv) cho nhóm A: mã bán chạy nhất tính theo số thùng bán trong ngày mốc,
# lấy MA_A_MOI_NCC mã đầu của mỗi nhãn rồi thêm các mã bán chạy tiếp theo cho đủ SO_MA_A. Bán TB/ngày giả định
# bằng lượng bán trong ngày mốc làm tròn lên thùng. Lead time là lead_time_ngay của nhà cung cấp (seed_import.py
# ghi vào Delivery Lead Time của giá nhập NCC). Min = bán/ngày × (lead time + NGAY_AN_TOAN),
# Max = Min + bán/ngày × NGAY_GIUA_HAI_LAN_DAT, bội số = số đơn vị mỗi thùng.
# Tồn đầu kỳ của các mã này được bù vào lô mới nhất cho đủ Min (xem bu_ton_kho).
SO_MA_A = 15
MA_A_MOI_NCC = 2
NGAY_AN_TOAN = 2
NGAY_GIUA_HAI_LAN_DAT = 7
# Nối với FEFO: hàng nhập về còn ít nhất CON_HAN_KHI_NHAN hạn dùng (như lô mới nhất của seed). Max phải bán hết
# trước khi lô đó xuống dưới mức hạn dùng cao nhất của khách, tức Max / bán mỗi ngày
# <= (CON_HAN_KHI_NHAN - mức cao nhất) × hạn dùng (ngày).
CON_HAN_KHI_NHAN = 0.70

TEN_RIENG = ["An Khang", "Bảo Trân", "Bích Ngọc", "Bình An", "Diễm My", "Đại Lợi", "Gia Huy", "Hiệp Thành",
             "Hòa Bình", "Hoàng Long", "Hồng Nhung", "Hồng Phúc", "Hữu Nghĩa", "Khánh Vy", "Kim Cúc",
             "Kim Ngân", "Kim Phượng", "Mai Lan", "Minh Châu", "Minh Tâm", "Mỹ Linh", "Ngọc Ánh", "Ngọc Hân",
             "Như Ý", "Phú Quý", "Phước Lộc", "Phương Thảo", "Quốc Bảo", "Song Hỷ", "Tài Lộc", "Tấn Phát",
             "Thành Đạt", "Thanh Bình", "Thanh Hương", "Thanh Tâm", "Thiên Phúc", "Thu Hà", "Trung Kiên",
             "Tú Anh", "Vạn Phát"]
XUNG_HO = ["Anh", "Bà", "Chị", "Chú", "Cô", "Dì", "Dượng", "Thím"]
THU = ["Hai", "Ba", "Tư", "Năm", "Sáu", "Bảy", "Tám", "Chín", "Mười", "Út"]
LOAI_QUAN = ["Quán bánh canh", "Quán bún", "Quán cơm", "Quán cơm tấm", "Quán hủ tiếu", "Quán lẩu",
             "Quán nướng", "Quán phở"]
NGANH_KCN = ["Bao bì", "Cơ khí", "Chế biến gạo", "Giày da", "May mặc", "Nhựa", "Thủy sản",
             "Thức ăn chăn nuôi"]
DUONG = ["3 Tháng 2", "30 Tháng 4", "Cách Mạng Tháng 8", "Đề Thám", "Hai Bà Trưng", "Hòa Bình",
         "Hùng Vương", "Lê Hồng Phong", "Lê Lợi", "Lý Tự Trọng", "Mậu Thân", "Nguyễn Trãi",
         "Nguyễn Văn Cừ", "Nguyễn Văn Linh", "Nguyễn Việt Hồng", "Phan Đình Phùng", "Trần Hưng Đạo",
         "Trần Ngọc Quế", "Trần Phú", "Trần Quang Diệu", "Trần Văn Khéo", "Xô Viết Nghệ Tĩnh"]
PHUONG = ["Phường An Bình", "Phường Bình Thủy", "Phường Cái Khế", "Phường Hưng Phú", "Phường Ninh Kiều",
          "Phường Tân An"]


def so(text, nguyen=False):
    """Đọc số kiểu 12.000 / 12,000 / 11,5 / 18.0. Ô trống trả về None.

    Một dấu phân cách đơn lẻ theo sau đúng 3 chữ số được hiểu là phân cách
    hàng nghìn khi trường là số nguyên (giá, số lượng), là dấu thập phân khi
    trường là số thực (kg, tọa độ).
    """
    s = re.sub(r"[\s đ₫%]", "", text or "")
    if not s:
        return None
    if "." in s and "," in s:
        thap_phan = "." if s.rfind(".") > s.rfind(",") else ","
        s = s.replace("," if thap_phan == "." else ".", "").replace(thap_phan, ".")
    elif s.count(".") + s.count(",") > 1:
        s = s.replace(".", "").replace(",", "")
    elif "." in s or "," in s:
        nguyen_phan, phan_le = re.split(r"[.,]", s)
        if nguyen and len(phan_le) == 3:
            s = nguyen_phan + phan_le
        else:
            s = nguyen_phan + "." + phan_le
    gia_tri = float(s)
    return int(round(gia_tri)) if nguyen and gia_tri == int(gia_tri) else gia_tri


def doc_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        cot = [c.strip() for c in reader.fieldnames]
        reader.fieldnames = cot
        return cot, [{k: (v or "").strip() for k, v in r.items() if k is not None} for r in reader]


def ghi_csv(path, cot, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cot)
        w.writeheader()
        w.writerows(rows)


def chia_ty_le(trong_so, tong):
    """Chia `tong` theo tỉ lệ `trong_so` (dict), phần dư cho phần lẻ lớn nhất."""
    tong_ts = sum(trong_so.values())
    if tong_ts <= 0:
        sys.exit("Tổng tỉ lệ phải lớn hơn 0")
    ket_qua = {k: v * tong // tong_ts for k, v in trong_so.items()}
    du = sorted(trong_so, key=lambda k: -(trong_so[k] * tong % tong_ts))
    for k in du[: tong - sum(ket_qua.values())]:
        ket_qua[k] += 1
    return ket_qua


def so_dvt(sp):
    return max(1, so(sp["so_dvt_moi_thung"], nguyen=True) or 1)


def kg_dong(sp, so_luong, dvt):
    kg = so(sp["kg_moi_thung"]) or 0.0
    return so_luong * kg if dvt == "thung" else so_luong * kg / so_dvt(sp)


def rai_deu(rows, k, rng):
    """Chọn k dòng, rải đều theo nhom_hang để mỗi nhóm hàng đều có mặt."""
    theo_nhom = defaultdict(list)
    for r in rows:
        theo_nhom[r["nhom_hang"]].append(r)
    co_khoa = []
    for nhom in sorted(theo_nhom):
        ds = theo_nhom[nhom]
        rng.shuffle(ds)
        co_khoa += [((i / len(ds), rng.random()), r) for i, r in enumerate(ds)]
    co_khoa.sort(key=lambda x: x[0])
    return [r for _, r in co_khoa[:k]]


def chon_san_pham(san_pham, so_ma, rng):
    theo_ncc = defaultdict(list)
    for r in san_pham:
        theo_ncc[r["ma_ncc"]].append(r)
    if so_ma < len(theo_ncc):
        sys.exit(f"--so-ma phải ít nhất bằng số nhãn ({len(theo_ncc)})")
    so_ma = min(so_ma, len(san_pham))
    chi_tieu = chia_ty_le({ncc: len(ds) for ncc, ds in sorted(theo_ncc.items())}, so_ma)
    for ncc in sorted(chi_tieu):
        if chi_tieu[ncc] == 0:
            lon_nhat = max(sorted(chi_tieu), key=chi_tieu.get)
            chi_tieu[lon_nhat] -= 1
            chi_tieu[ncc] = 1
    chon = []
    for ncc in sorted(theo_ncc):
        # Ưu tiên dòng có số đơn vị mỗi thùng là số thật, không phải ước lượng.
        that = [r for r in theo_ncc[ncc] if "so_dvt_moi_thung" not in r["uoc_luong"].split()]
        uoc = [r for r in theo_ncc[ncc] if "so_dvt_moi_thung" in r["uoc_luong"].split()]
        q = chi_tieu[ncc]
        chon += rai_deu(that, min(q, len(that)), rng)
        if q > len(that):
            chon += rai_deu(uoc, q - len(that), rng)
    return sorted(chon, key=lambda r: r["ma_sp"])


def tao_ten(nhom, rng):
    ong_ba = f"{rng.choice(XUNG_HO)} {rng.choice(THU)}"
    if nhom == "Tạp hóa":
        chu = ong_ba if rng.random() < 0.5 else rng.choice(TEN_RIENG)
        return f"{rng.choice(['Tạp hóa', 'Tiệm tạp hóa'])} {chu}"
    if nhom == "Minimart":
        return f"{rng.choice(['Minimart', 'Siêu thị mini', 'Cửa hàng tiện lợi'])} {rng.choice(TEN_RIENG)}"
    if nhom == "Quán ăn":
        chu = ong_ba if rng.random() < 0.6 else rng.choice(TEN_RIENG)
        return f"{rng.choice(LOAI_QUAN)} {chu}"
    if nhom == "Khách sạn":
        return f"Khách sạn {rng.choice(TEN_RIENG)}"
    return f"Căn tin Công ty {rng.choice(NGANH_KCN)} {rng.choice(TEN_RIENG)}"


def sinh_khach_hang(so_khach, thong_so, khung, rng):
    so_luong = chia_ty_le({n: thong_so[n]["ty_le"][0] for n in NHOM_KHACH}, so_khach)
    nhom_ds = [n for n in NHOM_KHACH for _ in range(so_luong[n])]
    rng.shuffle(nhom_ds)
    lat_min, lat_max, lon_min, lon_max = khung
    da_dung = set()
    khach = []
    for i, nhom in enumerate(nhom_ds, 1):
        ts = thong_so[nhom]
        for _ in range(50):
            ten = tao_ten(nhom, rng)
            if ten not in da_dung:
                break
        goc, stt = ten, 2
        while ten in da_dung:
            ten, stt = f"{goc} {stt}", stt + 1
        da_dung.add(ten)
        so_nha = str(rng.randint(1, 399))
        if rng.random() < 0.3:
            so_nha += f"/{rng.randint(1, 60)}"
        han_tt = rng.choice(ts["han_tt"])
        han_muc = ""
        if han_tt > 0:
            lo, hi = ts["han_muc"]
            han_muc = rng.randint(lo // 1_000_000, hi // 1_000_000) * 1_000_000
        khach.append(dict(
            ma_kh=f"KH{i:04d}",
            ten=ten,
            nhom_khach=nhom,
            dia_chi=f"{so_nha} {rng.choice(DUONG)}",
            phuong=rng.choice(PHUONG),
            thanh_pho="Cần Thơ",
            vi_do=f"{rng.uniform(lat_min, lat_max):.6f}",
            kinh_do=f"{rng.uniform(lon_min, lon_max):.6f}",
            han_thanh_toan_ngay=han_tt,
            han_muc_no=han_muc,
            han_dung_toi_thieu_pct=ts["hsd"][0] or "",
        ))
    return khach


def lam_tron(x):
    return int(x + 0.5)


def sinh_bang_gia(san_pham, thong_so):
    rows = []
    for nhom in NHOM_KHACH:
        giam = thong_so[nhom]["giam"][0]
        if not giam:
            continue
        pham_vi = PHAM_VI_GIAM.get(nhom)
        for sp in san_pham:
            if pham_vi and sp["nhom_hang"] not in pham_vi:
                continue
            rows.append(dict(
                nhom_khach=nhom,
                ma_sp=sp["ma_sp"],
                gia_ban=lam_tron(so(sp["gia_ban"], nguyen=True) * (100 - giam) / 100),
                so_luong_toi_thieu=thong_so[nhom]["thung_gia"][0] * so_dvt(sp),
            ))
    return rows


def sinh_dong(san_pham, nhom, ts, rng):
    pool = [sp for sp in san_pham if sp["nhom_hang"] not in KHONG_MUA.get(nhom, ())] or san_pham
    k = min(len(pool), rng.randint(*ts["so_dong"]))
    dong = []
    for sp in sorted(rng.sample(pool, k), key=lambda s: s["ma_sp"]):
        n = so_dvt(sp)
        if n > 1 and rng.random() * 100 < ts["ty_le_le"][0]:
            dong.append(dict(sp=sp, so_luong=rng.randint(max(1, n // 6), max(1, n // 2)), dvt="le"))
        else:
            dong.append(dict(sp=sp, so_luong=rng.randint(*ts["so_thung"]), dvt="thung"))
    return dong


def tai_don(don):
    return sum(kg_dong(d["sp"], d["so_luong"], d["dvt"]) for d in don["dong"])


def can_tai(ds_don, lo, hi, rng):
    """Chỉnh số thùng cho tới khi tổng tải các đơn nằm trong [lo, hi] kg."""
    def tong():
        return sum(tai_don(d) for d in ds_don)

    def dong_thung():
        return [d for don in ds_don for d in don["dong"] if d["dvt"] == "thung"]

    t = tong()
    if not lo <= t <= hi:
        # Co giãn đều số thùng về giữa khoảng, giữ chênh lệch giữa các nhóm khách.
        tai_le = sum(kg_dong(d["sp"], d["so_luong"], d["dvt"])
                     for don in ds_don for d in don["dong"] if d["dvt"] == "le")
        he_so = ((lo + hi) / 2 - tai_le) / max(t - tai_le, 1e-9)
        for d in dong_thung():
            d["so_luong"] = max(1, int(d["so_luong"] * he_so + 0.5))
        t = tong()
    # Tinh chỉnh từng thùng cho tới khi vào nửa giữa của khoảng, tránh sát biên.
    bien = (hi - lo) / 4
    for _ in range(100_000):
        if lo + bien <= t <= hi - bien:
            return
        if t > hi - bien:
            giam_duoc = [d for d in dong_thung() if d["so_luong"] > 1]
            if giam_duoc:
                d = rng.choices(giam_duoc, weights=[kg_dong(x["sp"], 1, "thung") for x in giam_duoc])[0]
                d["so_luong"] -= 1
            elif t <= hi:
                return
            else:
                bo_duoc = [don for don in ds_don if len(don["dong"]) > 1]
                if not bo_duoc:
                    sys.exit("Không thể giảm tải xuống dưới mức tối đa: thêm xe hoặc giảm --so-don")
                don = rng.choice(bo_duoc)
                don["dong"].pop(rng.randrange(len(don["dong"])))
        else:
            ds = dong_thung()
            if not ds and t >= lo:
                return
            if not ds:
                sys.exit("Không có dòng mua theo thùng để tăng tải")
            rng.choice(ds)["so_luong"] += 1
        t = tong()
    if not lo <= t <= hi:
        sys.exit("Không cân được tải đơn hàng")


def sinh_don_ban(khach, san_pham, xe, thong_so, args, rng):
    """Đơn trong ngày, mọi đơn xuất từ cùng một kho; một đơn có thể có hàng của nhiều nhãn."""
    if args.so_don >= len(khach):
        sys.exit("Số đơn phải nhỏ hơn số khách: mỗi khách tối đa một đơn mỗi ngày, cộng một đơn vượt tải")
    don = []
    for kh in rng.sample(khach, args.so_don):
        nhom = kh["nhom_khach"]
        don.append(dict(kh=kh, dong=sinh_dong(san_pham, nhom, thong_so[nhom], rng)))
    suc_chua = sum(xe)
    can_tai(don, suc_chua * args.tai_min / 100, suc_chua * args.tai_max / 100, rng)
    rng.shuffle(don)

    # Đơn vượt tải: khách chưa có đơn trong ngày, nặng hơn xe lớn nhất.
    da_co = {d["kh"]["ma_kh"] for d in don}
    con_lai = [kh for kh in khach if kh["ma_kh"] not in da_co]
    ung_vien = [kh for kh in con_lai if kh["nhom_khach"] == "Căn tin KCN"] or con_lai
    kh = rng.choice(ung_vien)
    nhom = kh["nhom_khach"]
    pool = [sp for sp in san_pham if sp["nhom_hang"] not in KHONG_MUA.get(nhom, ())] or san_pham
    muc = max(xe) * args.vuot_tai / 100
    # Lấy hàng nặng để số thùng hợp lý (vài chục thùng mỗi dòng).
    nang = sorted(pool, key=lambda s: (-(so(s["kg_moi_thung"]) or 0), s["ma_sp"]))[:10]
    chon = sorted(rng.sample(nang, min(4, len(nang))), key=lambda s: s["ma_sp"])
    dong = [dict(sp=sp, so_luong=math.ceil(muc / len(chon) / max(so(sp["kg_moi_thung"]) or 0.01, 0.01)),
                 dvt="thung") for sp in chon]
    don.append(dict(kh=kh, dong=dong))

    ngay = args.ngay_moc.strftime("%Y%m%d")
    for i, d in enumerate(don, 1):
        d["so_don"] = f"DB{ngay}-{i:03d}"
    return don


def sinh_vi_tri(ncc, san_pham):
    """Mỗi nhãn một dãy kệ A, B, C... theo thứ tự mã nhà cung cấp, trong dãy là các ô dãy-kệ-tầng.

    Trả về (các dòng vi_tri.csv, {mã sản phẩm: mã ô}). Hàng nặng luôn ở tầng 1, thiếu ô tầng 1 thì
    dùng chung ô. Hàng nhẹ mỗi mã một ô, xếp tầng 2 trở lên trước; hết ô thì dùng chung ô.
    """
    if len(ncc) > 26:
        sys.exit("Quá 26 nhà cung cấp, không đủ chữ cái đặt tên dãy kệ")
    ncc = sorted(ncc, key=lambda r: r["ma_ncc"])
    sp_cua_ncc = defaultdict(list)
    for sp in san_pham:
        sp_cua_ncc[sp["ma_ncc"]].append(sp)
    so_ke = chia_ty_le({r["ma_ncc"]: max(1, len(sp_cua_ncc[r["ma_ncc"]])) for r in ncc}, SO_KE)
    rows, o_cua_sp = [], {}
    for i, r in enumerate(ncc):
        day = chr(65 + i)
        ma_day = f"{KHO['ma_kho']}-{day}"
        rows.append(dict(ma_vi_tri=ma_day, ten=f"Dãy {day} - {r['ten']}", ma_cha="", ma_ncc=r["ma_ncc"],
                         day=i + 1, ke="", tang=""))
        o = [(ke, tang) for ke in range(1, max(1, so_ke[r["ma_ncc"]]) + 1) for tang in range(1, SO_TANG + 1)]
        rows += [dict(ma_vi_tri=f"{day}-{ke:02d}-{tang}", ten=f"{day}-{ke:02d}-{tang}", ma_cha=ma_day,
                      ma_ncc=r["ma_ncc"], day=i + 1, ke=ke, tang=tang) for ke, tang in o]
        ds = sorted(sp_cua_ncc[r["ma_ncc"]], key=lambda s: s["ma_sp"])
        nang = [sp for sp in ds if sp["nhom_hang"] in HANG_NANG]
        nhe = [sp for sp in ds if sp["nhom_hang"] not in HANG_NANG]
        tang_1 = [x for x in o if x[1] == 1]
        for k, sp in enumerate(nang):
            o_cua_sp[sp["ma_sp"]] = tang_1[k % len(tang_1)]
        con = sorted(set(o) - set(o_cua_sp[sp["ma_sp"]] for sp in nang), key=lambda x: (x[1] == 1, x[1], x[0]))
        for k, sp in enumerate(nhe):
            o_cua_sp[sp["ma_sp"]] = con[k % len(con)] if con else o[k % len(o)]
        for sp in ds:
            ke, tang = o_cua_sp[sp["ma_sp"]]
            o_cua_sp[sp["ma_sp"]] = f"{day}-{ke:02d}-{tang}"
    return rows, o_cua_sp


def ngay_toi_thieu(han_sp, pct):
    """Số ngày hạn dùng tối thiểu còn lại khi giao, cùng công thức với module pl_fefo_pick."""
    return math.ceil(pct * han_sp / 100) if pct and han_sp else 0


def dat_muc(ngay, han, han_sp, pct):
    """Lô hết hạn ngày `han` giao được cho khách cần còn `pct`% không, giao lúc GIO_GIAO ngày `ngay`."""
    if not han or not pct or not han_sp:
        return han is None or han >= ngay + dt.timedelta(days=1)
    return (han - ngay).days >= ngay_toi_thieu(han_sp, pct) + 1


def can_theo_muc(don):
    """{mã sp: {mức %: số đơn vị lẻ khách ở mức đó cần}}"""
    can = defaultdict(Counter)
    for d in don:
        muc = so(str(d["kh"]["han_dung_toi_thieu_pct"]), nguyen=True) or 0
        for x in d["dong"]:
            can[x["sp"]["ma_sp"]][muc] += x["so_luong"] * (so_dvt(x["sp"]) if x["dvt"] == "thung" else 1)
    return can


def du_theo_muc(lo, can, ngay, han_sp):
    """Các lô (hạn, số đơn vị) có đủ cho mọi mức khách không, dù đơn được giữ hàng theo thứ tự nào.

    Mỗi đơn lấy lô đạt mức của mình, lô hết hạn sớm trước (FEFO). Các tập lô đạt lồng nhau (đạt 60% thì
    đạt 50%), nên đủ khi với mọi mức m: tổng cần của khách có mức ≥ m không quá tồn các lô đạt m.
    """
    return all(sum(q for p, q in can.items() if p >= m) <=
               sum(sl for han, sl in lo if dat_muc(ngay, han, han_sp, m)) for m in set(can) | {0})


def sinh_ton_kho(san_pham, don, o_cua_sp, ngay, rng):
    can_muc = can_theo_muc(don)
    can = Counter({m: sum(c.values()) for m, c in can_muc.items()})

    def ngay_han(sp):
        return (so(sp["han_dung_thang"], nguyen=True) or 0) * 30

    sp_3_lo = max((sp for sp in san_pham if sp["ma_ncc"] == NCC_3_LO and ngay_han(sp)),
                  key=lambda sp: (ngay_han(sp), sp["ma_sp"]), default=None)
    if sp_3_lo and max(THANG_3_LO) * 30 >= ngay_han(sp_3_lo):
        sys.exit(f"{sp_3_lo['ma_sp']}: hạn dùng {sp_3_lo['han_dung_thang']} tháng, không đủ cho lô hết hạn sau "
                 f"{max(THANG_3_LO)} tháng mà ngày sản xuất vẫn trước ngày mốc")
    co_han = [sp for sp in san_pham if ngay_han(sp) and sp is not sp_3_lo]
    if len(co_han) < SO_LO_CAN_DATE + SO_LO_HET_HAN:
        sys.exit("Không đủ mã có hạn dùng để tạo lô cận date và lô hết hạn")
    them = rng.sample(co_han, SO_LO_CAN_DATE + SO_LO_HET_HAN)
    lo_them = {sp["ma_sp"]: "can_date" for sp in them[:SO_LO_CAN_DATE]}
    lo_them.update({sp["ma_sp"]: "het_han" for sp in them[SO_LO_CAN_DATE:]})

    rows = []
    for sp in san_pham:
        n = so_dvt(sp)
        so_thung = math.ceil(can[sp["ma_sp"]] / n) + rng.randint(*DU_TON_THUNG)
        han_sp = ngay_han(sp)
        lo = []  # (ngày sản xuất, hạn dùng, số thùng)
        if not han_sp:
            lo.append((ngay - dt.timedelta(days=rng.randint(5, 60)), None, so_thung))
        else:
            if sp is sp_3_lo:
                ds_han = [ngay + dt.timedelta(days=thang * 30) for thang in THANG_3_LO]
                ds_nsx = [han - dt.timedelta(days=han_sp) for han in ds_han]
            else:
                so_lo = 2 if sp["ma_sp"] in lo_them else rng.choice((2, 3))
                ds_nsx = [ngay - dt.timedelta(days=round(han_sp * (1 - rng.uniform(*con))))
                          for con in CON_HAN_LO[so_lo]]
                ds_han = [nsx + dt.timedelta(days=han_sp) for nsx in ds_nsx]
            con_lai = so_thung
            for i in range(len(ds_han) - 1):
                thung = rng.randint(1, max(1, con_lai // (len(ds_han) - i)))
                lo.append((ds_nsx[i], ds_han[i], thung))
                con_lai -= thung
            lo.append((ds_nsx[-1], ds_han[-1], con_lai))
            # Khách mức cao không lấy được lô cũ: chuyển dần thùng từ lô cũ sang lô mới nhất (mỗi lô giữ
            # ít nhất 1 thùng), hết thì thêm thùng vào lô mới nhất.
            while not du_theo_muc([(h, t * n) for _, h, t in lo], can_muc[sp["ma_sp"]], ngay, han_sp):
                cu = next((i for i in range(len(lo) - 1) if lo[i][2] > 1), None)
                if cu is not None:
                    lo[cu] = (lo[cu][0], lo[cu][1], lo[cu][2] - 1)
                lo[-1] = (lo[-1][0], lo[-1][1], lo[-1][2] + 1)
            loai = lo_them.get(sp["ma_sp"])
            if loai:
                han = ngay + dt.timedelta(days=rng.randint(5, CAN_DATE_NGAY)) if loai == "can_date" \
                    else ngay - dt.timedelta(days=rng.randint(3, 30))
                lo.insert(0, (han - dt.timedelta(days=han_sp), han, rng.randint(*THUNG_LO_THEM)))
        for nsx, han, thung in lo:
            rows.append(dict(ma_sp=sp["ma_sp"], ma_vi_tri=o_cua_sp[sp["ma_sp"]], so_lo=f"L{nsx:%y%m%d}",
                             ngay_sx=nsx.isoformat(), han_dung=han.isoformat() if han else "",
                             so_luong=thung * n))
    return rows


def sinh_quy_tac_ton(san_pham, ncc, don):
    """Nhóm A và Min/Max của từng mã, theo các hằng số ở đầu file."""
    ban = Counter({m: sum(c.values()) for m, c in can_theo_muc(don).items()})
    ncc_theo_ma = {r["ma_ncc"]: r for r in ncc}
    thieu = [m for m, r in ncc_theo_ma.items() if not so(r.get("lead_time_ngay"), nguyen=True)]
    if thieu:
        sys.exit(f"nha_cung_cap.csv: thiếu lead_time_ngay của {thieu}")
    theo_thung = sorted((sp for sp in san_pham if ban[sp["ma_sp"]]),
                        key=lambda sp: (-ban[sp["ma_sp"]] / so_dvt(sp), sp["ma_sp"]))
    chon = []
    for m in sorted(ncc_theo_ma):
        chon += [sp for sp in theo_thung if sp["ma_ncc"] == m][:MA_A_MOI_NCC]
    chon += [sp for sp in theo_thung if sp not in chon][:SO_MA_A - len(chon)]
    rows = []
    for sp in sorted(chon, key=lambda sp: sp["ma_sp"]):
        n = so_dvt(sp)
        ngay_ban = math.ceil(ban[sp["ma_sp"]] / n) * n
        lead = so(ncc_theo_ma[sp["ma_ncc"]]["lead_time_ngay"], nguyen=True)
        muc_min = ngay_ban * (lead + NGAY_AN_TOAN)
        rows.append(dict(ma_sp=sp["ma_sp"], ten_sp=sp["ten"], ma_ncc=sp["ma_ncc"],
                         ten_ncc=ncc_theo_ma[sp["ma_ncc"]]["ten"], ban_tb_ngay=ngay_ban, lead_time_ngay=lead,
                         min=muc_min, max=muc_min + ngay_ban * NGAY_GIUA_HAI_LAN_DAT, boi_so=n))
    return rows


def bu_ton_kho(ton_kho, quy_tac):
    """Mã có quy tắc tồn mà tổng tồn đầu kỳ dưới Min: thêm thùng vào lô mới nhất (dòng cuối của mã trong
    ton_kho, lô thường còn nhiều hạn dùng nhất) cho đủ Min. Không dùng số ngẫu nhiên, các file khác không đổi.
    Trả về danh sách (mã, lô, tồn trước, số thêm)."""
    da_bu = []
    for q in quy_tac:
        dong = [r for r in ton_kho if r["ma_sp"] == q["ma_sp"]]
        tong = sum(r["so_luong"] for r in dong)
        if tong < q["min"]:
            them = math.ceil((q["min"] - tong) / q["boi_so"]) * q["boi_so"]
            dong[-1]["so_luong"] += them
            da_bu.append((q["ma_sp"], dong[-1]["so_lo"], tong, them))
    return da_bu


def doc_nhom(gia_tri, thong_so):
    m = re.fullmatch(r"\s*(.+?)\.(\w+)\s*=\s*(.+?)\s*", gia_tri)
    if not m or m.group(1) not in thong_so or m.group(2) not in thong_so[m.group(1)]:
        sys.exit(f"--nhom không hợp lệ: {gia_tri!r}. Dạng: \"Nhóm.khóa=giá trị\", "
                 f"nhóm trong {NHOM_KHACH}, khóa trong {list(THONG_SO_NHOM['Tạp hóa'])}")
    nhom, khoa, gt = m.groups()
    so_hang = [int(re.sub(r"[._,\s]", "", x)) for x in re.split(r"[|-]", gt)]
    if khoa in ("han_muc", "so_dong", "so_thung") and len(so_hang) == 1:
        so_hang *= 2
    thong_so[nhom][khoa] = tuple(so_hang)


def doc_xe(gia_tri):
    if not re.fullmatch(r"\d+(,\d+)*", gia_tri):
        sys.exit(f"--xe không hợp lệ: {gia_tri!r}. Dạng: 1500,1500,2500,2500")
    return [int(x) for x in gia_tri.split(",")]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--danh-muc", type=Path, default=ROOT / "seed" / "danh_muc", help="thư mục danh mục đầu vào")
    p.add_argument("--out", type=Path, default=ROOT / "seed" / "demo", help="thư mục ghi bộ demo")
    p.add_argument("--seed", type=int, default=336, help="hạt giống ngẫu nhiên (mặc định 336)")
    p.add_argument("--ngay-moc", type=dt.date.fromisoformat, default=dt.date.today(),
                   help="ngày mốc YYYY-MM-DD: ngày đơn bán, ngày sản xuất và hạn dùng của lô tính theo ngày này "
                        "(mặc định hôm nay)")
    p.add_argument("--so-ma", type=int, default=150, help="số mã hàng (mặc định 150)")
    p.add_argument("--so-khach", type=int, default=300, help="số khách (mặc định 300)")
    p.add_argument("--so-don", type=int, default=80, help="số đơn trong ngày, chưa tính đơn vượt tải (mặc định 80)")
    p.add_argument("--tai-min", type=float, default=70, help="tải tối thiểu, %% tổng tải các xe (mặc định 70)")
    p.add_argument("--tai-max", type=float, default=85, help="tải tối đa, %% tổng tải các xe (mặc định 85)")
    p.add_argument("--vuot-tai", type=float, default=120,
                   help="tải đơn vượt tải, %% xe lớn nhất (mặc định 120)")
    p.add_argument("--xe", default="1500,1500,2500,2500", metavar="KG,KG,...",
                   help="tải trọng từng xe, mọi xe xuất phát từ kho (mặc định 1500,1500,2500,2500)")
    p.add_argument("--khung", nargs=4, type=float, default=[10.015, 10.055, 105.745, 105.782],
                   metavar=("VD_MIN", "VD_MAX", "KD_MIN", "KD_MAX"), help="khung tọa độ khách")
    p.add_argument("--nhom", action="append", default=[], metavar="NHÓM.KHÓA=GIÁ_TRỊ",
                   help="đổi thông số nhóm khách, ví dụ \"Tạp hóa.han_tt=0|7\" hoặc \"Minimart.so_thung=2-6\"")
    args = p.parse_args()
    if not 0 < args.tai_min <= args.tai_max:
        sys.exit("Cần 0 < --tai-min <= --tai-max")
    if args.vuot_tai <= 100:
        sys.exit("--vuot-tai phải lớn hơn 100")

    thong_so = {n: dict(ts) for n, ts in THONG_SO_NHOM.items()}
    for gt in args.nhom:
        doc_nhom(gt, thong_so)
    xe = doc_xe(args.xe)
    rng = random.Random(args.seed)

    cot_sp, danh_muc = doc_csv(args.danh_muc / "san_pham.csv")
    cot_ncc, ncc = doc_csv(args.danh_muc / "nha_cung_cap.csv")
    thieu = sorted({r["ma_ncc"] for r in danh_muc} - {r["ma_ncc"] for r in ncc})
    if thieu:
        sys.exit(f"Sản phẩm có nhà cung cấp không nằm trong nha_cung_cap.csv: {thieu}")

    san_pham = chon_san_pham(danh_muc, args.so_ma, rng)
    khach = sinh_khach_hang(args.so_khach, thong_so, args.khung, rng)
    bang_gia = sinh_bang_gia(san_pham, thong_so)
    don = sinh_don_ban(khach, san_pham, xe, thong_so, args, rng)
    vi_tri, o_cua_sp = sinh_vi_tri(ncc, san_pham)
    ton_kho = sinh_ton_kho(san_pham, don, o_cua_sp, args.ngay_moc, rng)
    quy_tac = sinh_quy_tac_ton(san_pham, ncc, don)
    da_bu = bu_ton_kho(ton_kho, quy_tac)

    args.out.mkdir(parents=True, exist_ok=True)
    ghi_csv(args.out / "san_pham.csv", cot_sp, san_pham)
    ghi_csv(args.out / "nha_cung_cap.csv", cot_ncc, ncc)
    ghi_csv(args.out / "khach_hang.csv",
            ["ma_kh", "ten", "nhom_khach", "dia_chi", "phuong", "thanh_pho", "vi_do", "kinh_do",
             "han_thanh_toan_ngay", "han_muc_no", "han_dung_toi_thieu_pct"], khach)
    ghi_csv(args.out / "bang_gia.csv", ["nhom_khach", "ma_sp", "gia_ban", "so_luong_toi_thieu"], bang_gia)
    ghi_csv(args.out / "kho.csv", ["ma_kho", "ten", "dia_chi", "thanh_pho", "vi_do", "kinh_do"], [KHO])
    ghi_csv(args.out / "vi_tri.csv", ["ma_vi_tri", "ten", "ma_cha", "ma_ncc", "day", "ke", "tang"], vi_tri)
    ghi_csv(args.out / "ton_kho.csv", ["ma_sp", "ma_vi_tri", "so_lo", "ngay_sx", "han_dung", "so_luong"],
            ton_kho)
    ghi_csv(args.out / "xe.csv", ["ma_xe", "loai_xe", "tai_trong_kg", "ma_kho"],
            [dict(ma_xe=f"XE{i:02d}", loai_xe=f"Xe tải {tai / 1000:g} tấn".replace(".", ","),
                  tai_trong_kg=tai, ma_kho=KHO["ma_kho"]) for i, tai in enumerate(xe, 1)])
    ghi_csv(args.out / "don_ban.csv", ["so_don", "ngay", "ma_kh", "ma_sp", "so_luong", "dvt"],
            [dict(so_don=d["so_don"], ngay=args.ngay_moc.isoformat(), ma_kh=d["kh"]["ma_kh"], ma_sp=x["sp"]["ma_sp"],
                  so_luong=x["so_luong"], dvt=x["dvt"])
             for d in don for x in d["dong"]])
    ghi_csv(args.out / "reorder_rules.csv", ["ma_sp", "ten_sp", "ma_ncc", "ten_ncc", "ban_tb_ngay",
                                             "lead_time_ngay", "min", "max", "boi_so"], quy_tac)

    in_tom_tat(args, ncc, san_pham, khach, bang_gia, don, vi_tri, ton_kho, xe)
    in_quy_tac(quy_tac, da_bu, ton_kho, san_pham, max(ts["hsd"][0] for ts in thong_so.values()))


def in_tom_tat(args, ncc, san_pham, khach, bang_gia, don, vi_tri, ton_kho, xe):
    ten_ncc = {r["ma_ncc"]: r["ten"] for r in ncc}
    day_cua_ncc = {r["ma_ncc"]: r["ma_vi_tri"] for r in vi_tri if not r["ma_cha"]}
    o = [r for r in vi_tri if r["ma_cha"]]
    so_o = Counter(r["ma_ncc"] for r in o)
    print(f"Đã ghi 10 file vào {args.out} (seed={args.seed}, ngày mốc {args.ngay_moc.isoformat()})")
    print(f"\n{KHO['ten']} ({KHO['ma_kho']}), {KHO['dia_chi']}, {KHO['thanh_pho']}: "
          f"{len(day_cua_ncc)} dãy kệ, {len(o)} ô, {len(xe)} xe " + ", ".join(f"{t:,} kg" for t in xe))
    dem_ncc = Counter(sp["ma_ncc"] for sp in san_pham)
    print(f"\nSản phẩm: {len(san_pham)} mã, {len(dem_ncc)} nhãn")
    for m in sorted(dem_ncc):
        print(f"  {m} {ten_ncc.get(m, ''):<18} {dem_ncc[m]:>4}  -> {day_cua_ncc[m]}, {so_o[m]} ô")
    dem_nhom = Counter(kh["nhom_khach"] for kh in khach)
    print(f"\nKhách hàng: {len(khach)}")
    for n in NHOM_KHACH:
        print(f"  {n:<12} {dem_nhom[n]:>4}")
    print(f"\nBảng giá: {len(bang_gia)} dòng " +
          ", ".join(f"{n} {c}" for n, c in Counter(r['nhom_khach'] for r in bang_gia).items()))

    don_thuong, vuot = don[:-1], don[-1]
    tai = sum(tai_don(d) for d in don_thuong)
    suc_chua = sum(xe)
    print(f"\nĐơn bán: {len(don_thuong)} đơn + 1 đơn vượt tải")
    print(f"  {sum(len(d['dong']) for d in don_thuong)} dòng, {tai:,.1f} kg / {suc_chua:,} kg xe = "
          f"{tai / suc_chua:.1%} (yêu cầu {args.tai_min:g}-{args.tai_max:g}%)")
    print(f"  Đơn có hàng của nhiều nhãn: {sum(len({x['sp']['ma_ncc'] for x in d['dong']}) > 1 for d in don)}")
    print(f"  Dòng mua lẻ: {sum(x['dvt'] == 'le' for d in don_thuong for x in d['dong'])}")
    print(f"  Đơn vượt tải {vuot['so_don']} ({vuot['kh']['ma_kh']} {vuot['kh']['nhom_khach']}): "
          f"{tai_don(vuot):,.1f} kg, xe lớn nhất {max(xe):,} kg")

    moc = args.ngay_moc
    ngay = moc.isoformat()
    con_han = [r for r in ton_kho if not r["han_dung"] or r["han_dung"] >= ngay]
    het_han = [r for r in ton_kho if r["han_dung"] and r["han_dung"] < ngay]
    gioi_han = (moc + dt.timedelta(days=CAN_DATE_NGAY)).isoformat()
    can_date = [r for r in con_han if r["han_dung"] and r["han_dung"] <= gioi_han]
    so_lo = Counter(r["ma_sp"] for r in ton_kho)
    print(f"\nTồn kho: {len(ton_kho)} lô, {len(so_lo)} mã, mỗi mã {min(so_lo.values())}-{max(so_lo.values())} lô; "
          f"cận date (còn ≤ {CAN_DATE_NGAY} ngày) {len(can_date)}, hết hạn {len(het_han)}")
    for r in can_date + het_han:
        print(f"  {r['ma_sp']} {r['so_lo']} hạn {r['han_dung']} tại {r['ma_vi_tri']}")
    def ngay_(s):
        return dt.date.fromisoformat(s)

    lech = [t * 30 for t in THANG_3_LO]
    for m in sorted(so_lo):
        ds = [r for r in ton_kho if r["ma_sp"] == m]
        if m.startswith(NCC_3_LO) and sorted((ngay_(r["han_dung"]) - moc).days for r in ds) == lech:
            print(f"  Mã 3 lô: {m}")
            for r in ds:
                nsx, han = ngay_(r["ngay_sx"]), ngay_(r["han_dung"])
                print(f"    {r['so_lo']} NSX {nsx} hạn {han}, còn {(han - moc).days / (han - nsx).days:.1%} hạn dùng")
    tang_cua_o = {r["ma_vi_tri"]: r["tang"] for r in o}
    o_cua_sp = {r["ma_sp"]: r["ma_vi_tri"] for r in ton_kho}
    nang = [sp["ma_sp"] for sp in san_pham if sp["nhom_hang"] in HANG_NANG]
    print(f"  Hàng nặng ở tầng 1: {sum(tang_cua_o[o_cua_sp[m]] == 1 for m in nang)}/{len(nang)} mã")

    thang_cua_sp = {sp["ma_sp"]: so(sp["han_dung_thang"], nguyen=True) or 0 for sp in san_pham}
    can_muc = can_theo_muc(don)
    thuong = [r for r in con_han if r not in can_date]
    lo_cua_sp = defaultdict(list)
    for r in thuong:
        lo_cua_sp[r["ma_sp"]].append((ngay_(r["han_dung"]) if r["han_dung"] else None, r["so_luong"]))
    du_hang = all(du_theo_muc(lo_cua_sp[m], c, moc, thang_cua_sp[m] * 30) for m, c in can_muc.items())
    muc_thap = min(int(so(str(kh["han_dung_toi_thieu_pct"]), nguyen=True) or 0) for kh in khach)
    duoi_muc = [r for r in thuong if r["han_dung"] and
                not dat_muc(moc, ngay_(r["han_dung"]), thang_cua_sp[r["ma_sp"]] * 30, muc_thap)]
    can_date_dat = [r for r in can_date + het_han
                    if dat_muc(moc, ngay_(r["han_dung"]), thang_cua_sp[r["ma_sp"]] * 30, muc_thap)]
    ncc_cua_o = {r["ma_vi_tri"]: r["ma_ncc"] for r in o}
    ncc_cua_sp = {sp["ma_sp"]: sp["ma_ncc"] for sp in san_pham}
    dung_day = all(ncc_cua_o.get(r["ma_vi_tri"]) == ncc_cua_sp[r["ma_sp"]] for r in ton_kho)
    lo_trung = len({(r["ma_sp"], r["so_lo"]) for r in ton_kho}) != len(ton_kho)
    nsx_sau_moc = [r for r in ton_kho if ngay_(r["ngay_sx"]) > moc]
    qua_han_dung = [r for r in ton_kho if r["han_dung"] and
                    (ngay_(r["han_dung"]) - ngay_(r["ngay_sx"])).days > thang_cua_sp[r["ma_sp"]] * 30]
    so_don_kh = Counter(d["kh"]["ma_kh"] for d in don)
    print(f"\nKiểm tra: mỗi khách tối đa 1 đơn {'OK' if max(so_don_kh.values()) == 1 else 'LỖI'}; "
          f"lô thường đủ cho mọi đơn theo mức hạn dùng của khách {'OK' if du_hang else 'LỖI'}; "
          f"lô thường đạt mức thấp nhất ({muc_thap}%) {'LỖI' if duoi_muc else 'OK'}; "
          f"lô cận date, hết hạn không đạt mức nào {'LỖI' if can_date_dat else 'OK'}; "
          f"tồn nằm trong ô của dãy đúng nhãn {'OK' if dung_day else 'LỖI'}; "
          f"số lô không trùng {'LỖI' if lo_trung else 'OK'}; "
          f"NSX không sau ngày mốc {'LỖI' if nsx_sau_moc else 'OK'}; "
          f"hạn dùng - NSX không vượt hạn dùng của mã {'LỖI' if qua_han_dung else 'OK'}")


def in_quy_tac(quy_tac, da_bu, ton_kho, san_pham, muc_cao):
    print(f"\nQuy tắc tồn Min/Max: {len(quy_tac)} mã nhóm A, "
          + ", ".join(f"{m} {c}" for m, c in sorted(Counter(q["ma_ncc"] for q in quy_tac).items())))
    for ma, lo, truoc, them in da_bu:
        print(f"  Bù tồn {ma} lô {lo}: {truoc} + {them} = {truoc + them}")
    tong = Counter()
    for r in ton_kho:
        tong[r["ma_sp"]] += r["so_luong"]
    duoi_min = [q["ma_sp"] for q in quy_tac if tong[q["ma_sp"]] < q["min"]]
    han = {sp["ma_sp"]: (so(sp["han_dung_thang"], nguyen=True) or 0) * 30 for sp in san_pham}
    qua_han = [q["ma_sp"] for q in quy_tac if han[q["ma_sp"]] and
               q["max"] / q["ban_tb_ngay"] > (CON_HAN_KHI_NHAN - muc_cao / 100) * han[q["ma_sp"]]]
    print(f"Kiểm tra: tồn đầu kỳ của mã nhóm A không dưới Min {'LỖI ' + str(duoi_min) if duoi_min else 'OK'}; "
          f"Max bán hết trước khi lô nhập (còn {CON_HAN_KHI_NHAN:.0%}) xuống dưới {muc_cao}% hạn dùng "
          f"{'LỖI ' + str(qua_han) if qua_han else 'OK'}")


if __name__ == "__main__":
    main()
