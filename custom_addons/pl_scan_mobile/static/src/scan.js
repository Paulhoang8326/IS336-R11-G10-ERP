/* Trang quét kho cho điện thoại. Camera đọc mã liên tục (ZXing có sẵn trong Odoo), mỗi mã gửi về /scan/api/.
 * Server quyết định đúng sai; trang này chỉ hiển thị và nhắc bước. */
(function () {
    "use strict";

    const $ = (id) => document.getElementById(id);
    const esc = (s) =>
        String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[c]);

    const TEN_LOAI = {nhap: "Nhận hàng", xuat: "Soạn hàng xuất"};
    // Icon vẽ bằng SVG nét 2px (cùng một kiểu viền), không dùng ký tự hay emoji. Đi kèm chữ nên ẩn với trình đọc.
    const ICON = {
        nhap: '<path d="M12 3v11m0 0-4-4m4 4 4-4"/><path d="M4 14v5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5"/>',
        xuat: '<path d="M12 15V4m0 0L8 8m4-4 4 4"/><path d="M4 14v5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5"/>',
        kiem_ke: '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M9 11l2 2 4-4M9 17h6"/>',
        dung: '<path d="m5 12 5 5 9-10"/>',
        sai: '<path d="M12 8v5m0 3.5v.01"/><circle cx="12" cy="12" r="9"/>',
        mui_ten: '<path d="m9 6 6 6-6 6"/>',
    };
    const icon = (ten, lop) =>
        '<svg class="icon ' + (lop || "") + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICON[ten] + "</svg>";
    // Các bước quét theo loại màn hình: [khóa trong dang_quet, tên bước]. "sl" là bước nhập số.
    const BUOC = {
        nhap: [["o_dich", "Ô cất"], ["sp", "Sản phẩm"], ["lo", "Số lô"], ["sl", "Số lượng"]],
        xuat: [["o", "Ô lấy"], ["sp", "Sản phẩm"], ["lo", "Số lô"]],
        kiem_ke: [["o", "Ô kệ"], ["sp", "Sản phẩm"], ["lo", "Số lô"], ["sl", "Số đếm"]],
    };
    // trang: "nha" | "ds" | "phieu" | "kiem_ke"
    const tt = {trang: "nha", loai: null, man_hinh: null, dang_gui: false, ma_cuoi: "", luc_cuoi: 0, han_dung: "", hoi_han: null};

    // ------------------------------------------------------------------ gọi server

    async function goi(duong, params) {
        const r = await fetch("/scan/api/" + duong, {
            method: "POST",
            credentials: "same-origin",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({jsonrpc: "2.0", method: "call", params: params || {}, id: Date.now()}),
        });
        const d = await r.json().catch(() => null);
        if (!d) {
            throw new Error("Không kết nối được máy chủ (" + r.status + ")");
        }
        if (d.error) {
            const ten = d.error.data && d.error.data.name;
            if (ten && ten.indexOf("SessionExpired") >= 0) {
                location.href = "/web/login?redirect=/scan";
                return new Promise(() => {});
            }
            throw new Error((d.error.data && d.error.data.message) || d.error.message);
        }
        return d.result;
    }

    // ------------------------------------------------------------------ âm thanh, màu báo

    let am = null;
    function bip(dung) {
        try {
            am = am || new (window.AudioContext || window.webkitAudioContext)();
            const o = am.createOscillator();
            const g = am.createGain();
            o.type = "square";
            o.frequency.value = dung ? 1400 : 220;
            g.gain.value = 0.08;
            o.connect(g).connect(am.destination);
            o.start();
            o.stop(am.currentTime + (dung ? 0.09 : 0.45));
        } catch (e) {
            /* không có âm thanh thì thôi */
        }
    }
    // iOS chỉ cho phát âm thanh sau một lần chạm.
    document.addEventListener(
        "touchstart",
        () => {
            try {
                am = am || new (window.AudioContext || window.webkitAudioContext)();
                am.resume();
            } catch (e) {
                /* bỏ qua */
            }
        },
        {once: true}
    );

    let hen_bao = null;
    function bao(loai, noi_dung) {
        const el = $("thong_bao");
        clearTimeout(hen_bao);
        el.className = loai || "";
        el.innerHTML = noi_dung ? (loai === "loi" || loai === "luu_y" ? icon("sai") : loai === "ok" ? icon("dung") : "") + "<span>" + esc(noi_dung) + "</span>" : "";
        if (noi_dung) {
            // Báo đúng tự ẩn nhanh; báo lỗi để lâu hơn cho kịp đọc, quét mã khác thì thay ngay.
            hen_bao = setTimeout(() => bao("", ""), loai === "ok" ? 2500 : 6000);
        }
        if (loai === "luu_y") {
            bip(false); // quét được nhưng khác gợi ý: không nháy xanh để người quét nhìn lại
        }
        if (loai === "ok" || loai === "loi") {
            document.body.classList.remove("nhay_ok", "nhay_loi");
            void document.body.offsetWidth;
            document.body.classList.add(loai === "ok" ? "nhay_ok" : "nhay_loi");
            setTimeout(() => document.body.classList.remove("nhay_ok", "nhay_loi"), loai === "ok" ? 700 : 1200);
            bip(loai === "ok");
            if (navigator.vibrate) {
                navigator.vibrate(loai === "ok" ? 60 : [120, 80, 120]);
            }
        }
    }

    function nhac(cau, can, nhan_can) {
        $("cau").textContent = cau || "";
        $("can").innerHTML = can ? "<small>" + esc(nhan_can || "Cần quét") + "</small><b>" + esc(can) + "</b>" : "";
        $("can").hidden = !can;
    }

    function dau(tieu_de, phu_de, lui) {
        $("tieu_de").textContent = tieu_de;
        $("phu_de").textContent = phu_de || "";
        $("nut_lui").hidden = !lui;
    }

    // ------------------------------------------------------------------ các trang

    async function veNha() {
        tt.trang = "nha";
        tt.man_hinh = null;
        const tq = await goi("tong_quan");
        dau(tq.cong_ty, "Máy quét: " + tq.nguoi_dung, false);
        nhac("Quét mã phiếu, hoặc chọn việc", "");
        $("noi_dung").innerHTML =
            '<div class="o_lon">' +
            oLon("nhap", "Nhận hàng", tq.nhap + " phiếu chờ nhận", tq.nhap) +
            oLon("xuat", "Soạn hàng xuất", tq.xuat + " phiếu chờ soạn", tq.xuat) +
            oLon("kiem_ke", "Kiểm kê", "Đếm theo ô kệ", null) +
            "</div>";
    }

    function oLon(di, ten, mo_ta, so_phieu) {
        return (
            '<button data-di="' + di + '">' + icon(di, "icon_o") + "<span class=\"chu\"><b>" + ten + "</b><small>" + mo_ta +
            "</small></span>" + (so_phieu ? '<span class="dem" aria-hidden="true">' + so_phieu + "</span>" : "") +
            icon("mui_ten", "icon_sau") + "</button>"
        );
    }

    async function veDs(loai) {
        tt.trang = "ds";
        tt.loai = loai;
        tt.man_hinh = null;
        const ds = await goi("danh_sach", {loai});
        dau(TEN_LOAI[loai], ds.length + " phiếu đang chờ", true);
        nhac("Quét mã phiếu, hoặc chọn phiếu", "");
        $("noi_dung").innerHTML = ds.length
            ? '<ul class="ds">' +
              ds
                  .map(
                      (p) =>
                          '<li><button data-phieu="' + p.id + '"><span class="chu"><b>' + esc(p.ten) + "</b><span>" + esc(p.doi_tac) +
                          "</span><small>" + esc(p.nguon) + " · " + esc(p.ngay) + " · " + p.so_sp + " sản phẩm</small></span>" +
                          (p.soan ? '<span class="nhan' + (p.thieu ? " thieu" : "") + '">' + esc(p.soan) + "</span>" : "") +
                          icon("mui_ten", "icon_sau") + "</button></li>"
                  )
                  .join("") +
              "</ul>"
            : '<p class="trong">Không có phiếu nào đang chờ.</p>';
    }

    function thanhBuoc(kq, loai) {
        const d = kq.dang_quet;
        let dang = -1;
        const cac = BUOC[loai].map(([khoa, ten], i) => {
            const gia_tri = khoa === "sl" ? "" : d[khoa];
            let lop = gia_tri ? "xong" : "";
            if (dang < 0 && !gia_tri && (khoa !== "sl" || kq.buoc.nhap_so_luong)) {
                if (khoa === "sl" || !kq.buoc.nhap_so_luong) {
                    dang = i;
                    lop = "dang";
                }
            }
            return (
                '<li class="' + lop + '"' + (lop === "dang" ? ' aria-current="step"' : "") + '><span class="so_buoc">' +
                (gia_tri ? icon("dung") : i + 1) + '</span><span class="chu"><small>' + ten + "</small><b>" +
                esc(gia_tri || (lop === "dang" ? "Đang chờ" : "—")) + "</b></span></li>"
            );
        });
        const co_gi = BUOC[loai].some(([khoa]) => khoa !== "sl" && d[khoa]);
        return (
            '<div class="buoc"><ol>' + cac.join("") + "</ol>" +
            (co_gi ? '<button type="button" id="nut_lam_lai" class="phu">Quét lại từ đầu</button>' : "") + "</div>"
        );
    }

    function oSoLuong(kq, nhan_nut) {
        if (!kq.buoc.nhap_so_luong) {
            return "";
        }
        const thung = (kq.dang_quet.thung || [])
            .map((t) => '<button type="button" class="phu" data-cong="' + t.sl + '">+ ' + esc(t.ten) + "</button>")
            .join("");
        return (
            '<form id="f_so_luong" class="so_luong">' + oHan(kq.han) +
            '<label for="o_so_luong" class="an">' + esc(kq.buoc.cau) + "</label>" +
            '<div class="hang"><input id="o_so_luong" type="number" inputmode="decimal" step="any" min="0" value="' +
            esc(kq.goi_y_sl) + '" required/><span class="dvt">' + esc(kq.dang_quet.dvt) + "</span>" +
            '<button class="chinh">' + nhan_nut + "</button></div>" +
            (thung ? '<div class="thung">' + thung + '<button type="button" class="phu" data-cong="xoa">Xóa số</button></div>' : "") +
            "</form>"
        );
    }

    // Hạn dùng khi nhận hàng: lô mới thì phải nhập, lô đã có thì chỉ hiện hạn đang lưu.
    function oHan(han) {
        if (!han) {
            return "";
        }
        if (han.nhap) {
            return (
                '<label class="han">Hạn dùng in trên bao bì' +
                '<input id="o_han" type="date" required value="' + esc(tt.han_dung || "") + '"/></label>'
            );
        }
        return (
            '<p class="han co' + (han.thap ? " thap" : "") + '">HSD đang lưu: <b>' + esc(han.ngay) + "</b>" +
            (han.pct === null ? "" : " · còn " + han.pct + "%") + "</p>"
        );
    }

    function vePhieu(kq) {
        tt.trang = "phieu";
        tt.man_hinh = kq.man_hinh;
        const p = kq.phieu;
        dau(p.ten, p.doi_tac + (p.nguon ? " · " + p.nguon : ""), true);
        nhac(kq.buoc.cau, kq.buoc.can, kq.buoc.nhan_can);
        if (kq.thong_bao.noi_dung) {
            bao(kq.thong_bao.loai, kq.thong_bao.noi_dung);
        }
        const dong = kq.dong
            .map((d) => {
                const du = d.da >= d.can;
                const ct = d.chi_tiet
                    .map((c) => '<li class="' + (c.xong ? "xong" : "") + '">' + esc(c.o) + (c.lo ? " · lô " + esc(c.lo) : "") + " · " + c.sl + "</li>")
                    .join("");
                const phan_tram = d.can ? Math.min(100, Math.round((d.da / d.can) * 100)) : 0;
                return (
                    '<li class="' + (du ? "du" : "") + '"><div class="dong_dau"><b>' + esc(d.sp) + "</b><span>" + d.da + " / " +
                    d.can + " " + esc(d.dvt) + '</span></div><div class="tien_do" role="progressbar" aria-valuemin="0" aria-valuemax="' +
                    d.can + '" aria-valuenow="' + d.da + '"><i style="width:' + phan_tram + '%"></i></div>' +
                    (d.o_goi_y ? '<p class="goi_y_o">Ô gợi ý: <b>' + esc(d.o_goi_y) + "</b></p>" : "") +
                    (ct ? "<ul>" + ct + "</ul>" : "") + "</li>"
                );
            })
            .join("");
        let hoi = "";
        if (kq.hoi_bo_sung) {
            hoi =
                '<div class="hoi"><p>Phiếu chưa đủ hàng. Phần còn thiếu xử lý thế nào?</p>' +
                '<button data-bo-sung="1" class="chinh">Tạo phiếu bổ sung</button>' +
                '<button data-bo-sung="0" class="phu">Không, bỏ phần thiếu</button></div>';
        }
        if (kq.hoi_soan_thieu) {
            hoi =
                '<div class="hoi"><p>Chưa lấy đủ hàng. Kết thúc soạn thiếu? Phiếu được đánh dấu thiếu để điều phối biết.</p>' +
                '<button data-soan-thieu="1" class="chinh">Kết thúc, ghi soạn thiếu</button>' +
                '<button data-soan-thieu="0" class="phu">Soạn tiếp</button></div>';
        }
        if (kq.hoi_han) {
            tt.hoi_han = kq;
            hoi =
                '<div class="hoi canh_bao" role="alert"><p>' + esc(kq.hoi_han.noi_dung) + "</p>" +
                '<button data-dong-y-han="0" class="chinh">Sửa hạn dùng</button>' +
                '<button data-dong-y-han="1" class="phu">Vẫn nhận lô này</button></div>';
            bip(false);
        }
        $("noi_dung").innerHTML =
            hoi + (kq.khac_o ? '<p class="khac_o" role="status">' + icon("sai") + "<span>" + esc(kq.khac_o) + ". Vẫn nhận được.</span></p>" : "") +
            (kq.hoi_han ? "" : oSoLuong(kq, p.loai === "nhap" ? "Nhận" : "Lấy")) + thanhBuoc(kq, p.loai) +
            '<h2 class="muc"><span>Hàng trong phiếu</span><span>Đã / Cần</span></h2><ul class="dong">' + dong + "</ul>" +
            (kq.da_lay && !hoi
                ? '<button id="nut_hoan_tat" class="hoan_tat">' + (p.loai === "xuat" ? "Kết thúc soạn" : "Hoàn tất phiếu") + "</button>"
                : "");
        if (hoi) {
            // Nút bấm nằm cuối trang, câu hỏi nằm đầu trang: cuộn tới câu hỏi.
            document.querySelector(".hoi").scrollIntoView({block: "center"});
        }
        focusSoLuong();
    }

    function veKiemKe(kq) {
        tt.trang = "kiem_ke";
        tt.man_hinh = kq.man_hinh;
        dau("Kiểm kê", kq.da_dem.length + " dòng đã đếm, chờ duyệt", true);
        nhac(kq.buoc.cau, kq.buoc.can);
        if (kq.thong_bao.noi_dung) {
            bao(kq.thong_bao.loai, kq.thong_bao.noi_dung);
        }
        const dem = kq.da_dem
            .map((q) => '<li><div class="dong_dau"><b>' + esc(q.sp) + "</b><span>" + q.dem + " " + esc(q.dvt) + "</span></div><ul><li>" +
                esc(q.o) + (q.lo ? " · lô " + esc(q.lo) : "") + "</li></ul></li>")
            .join("");
        $("noi_dung").innerHTML =
            oSoLuong(kq, "Ghi") + thanhBuoc(kq, "kiem_ke") +
            '<p class="ghi_chu">Chỉ ghi số đếm. Quản lý kho duyệt chênh lệch trên Odoo (Physical Inventory › Apply).</p>' +
            (dem ? '<h2 class="muc"><span>Đã đếm</span><span>Số đếm</span></h2><ul class="dong">' + dem + "</ul>" : "");
        focusSoLuong();
    }

    function focusSoLuong() {
        const han = $("o_han");
        if (han && !han.value) {
            han.focus();
            return;
        }
        const o = $("o_so_luong");
        if (o) {
            o.focus();
            o.select();
        }
    }

    function ve(kq) {
        if (kq.loi) {
            bao("loi", kq.loi);
            return;
        }
        if (kq.xong) {
            const loai = tt.loai || "nhap";
            const ket_qua = kq.da_soan
                ? kq.thieu ? " soạn thiếu, chờ giao" : " đã soạn, chờ giao"
                : " đã hoàn tất" + (kq.bo_sung ? ", phần thiếu chuyển sang " + kq.bo_sung : "");
            bao("ok", kq.xong + ket_qua);
            return veDs(loai);
        }
        if (kq.man_hinh.loai === "kiem_ke") {
            veKiemKe(kq);
        } else {
            tt.loai = kq.phieu.loai;
            vePhieu(kq);
        }
    }

    // ------------------------------------------------------------------ xử lý mã quét được

    async function xuLyMa(ma) {
        ma = (ma || "").trim();
        if (!ma || tt.dang_gui) {
            return;
        }
        const bay_gio = Date.now();
        if (ma === tt.ma_cuoi && bay_gio - tt.luc_cuoi < 2500) {
            return; // camera đọc lại cùng mã liên tục
        }
        tt.ma_cuoi = ma;
        tt.luc_cuoi = bay_gio;
        await lam(async () => {
            if (tt.trang === "nha" || tt.trang === "ds") {
                const kq = await goi("mo_phieu", {ma});
                if (!kq.loi) {
                    bao("ok", "Mở " + kq.phieu.ten);
                }
                ve(kq);
            } else {
                ve(await goi("quet", {man_hinh: tt.man_hinh, ma}));
            }
        });
    }

    async function lam(viec) {
        tt.dang_gui = true;
        document.body.classList.add("dang_gui");
        document.body.setAttribute("aria-busy", "true");
        try {
            await viec();
        } catch (e) {
            bao("loi", e.message);
        } finally {
            tt.dang_gui = false;
            document.body.classList.remove("dang_gui");
            document.body.removeAttribute("aria-busy");
        }
    }

    // ------------------------------------------------------------------ bấm, gõ

    $("noi_dung").addEventListener("click", (ev) => {
        const b = ev.target.closest("button");
        if (!b) {
            return;
        }
        if (b.dataset.di === "kiem_ke") {
            lam(async () => ve(await goi("mo_kiem_ke")));
        } else if (b.dataset.di) {
            lam(() => veDs(b.dataset.di));
        } else if (b.dataset.phieu) {
            lam(async () => ve(await goi("mo_phieu", {picking_id: +b.dataset.phieu})));
        } else if (b.id === "nut_lam_lai") {
            lam(async () => {
                bao("", "");
                ve(await goi("lam_lai", {man_hinh: tt.man_hinh}));
            });
        } else if (b.id === "nut_hoan_tat") {
            lam(async () => ve(await goi("hoan_tat", {man_hinh: tt.man_hinh})));
        } else if (b.dataset.boSung) {
            lam(async () => ve(await goi("hoan_tat", {man_hinh: tt.man_hinh, phieu_bo_sung: b.dataset.boSung === "1"})));
        } else if (b.dataset.soanThieu) {
            lam(async () =>
                ve(
                    b.dataset.soanThieu === "1"
                        ? await goi("hoan_tat", {man_hinh: tt.man_hinh, soan_thieu: true})
                        : await goi("mo_phieu", {picking_id: tt.man_hinh.picking_id})
                )
            );
        } else if (b.dataset.dongYHan) {
            const h = tt.hoi_han.hoi_han;
            if (b.dataset.dongYHan === "1") {
                tt.han_dung = "";
                lam(async () =>
                    ve(await goi("so_luong", {man_hinh: tt.man_hinh, so_luong: h.so_luong, han_dung: h.han_dung, dong_y_han: true}))
                );
            } else {
                // Chưa ghi gì: vẽ lại ô nhập với số vừa gõ.
                bao("", "");
                ve(Object.assign({}, tt.hoi_han, {hoi_han: null, goi_y_sl: h.so_luong, thong_bao: {}}));
            }
        } else if (b.dataset.cong) {
            const o = $("o_so_luong");
            o.value = b.dataset.cong === "xoa" ? "" : (parseFloat(o.value) || 0) + parseFloat(b.dataset.cong);
        }
    });

    $("noi_dung").addEventListener("submit", (ev) => {
        ev.preventDefault();
        const sl = $("o_so_luong").value;
        const han = $("o_han");
        const tham_so = {man_hinh: tt.man_hinh, so_luong: sl};
        if (han) {
            tham_so.han_dung = tt.han_dung = han.value;
        }
        lam(async () => {
            const kq = await goi("so_luong", tham_so);
            if (!kq.loi && !kq.hoi_han) {
                tt.han_dung = ""; // đã ghi: lô sau nhập hạn riêng
            }
            ve(kq);
        });
    });

    $("nut_lui").addEventListener("click", () => {
        bao("", "");
        if (tt.trang === "phieu") {
            lam(() => veDs(tt.loai));
        } else {
            lam(veNha);
        }
    });

    function guiTay() {
        const o = $("o_ma");
        const ma = o.value;
        o.value = "";
        tt.ma_cuoi = "";
        xuLyMa(ma);
    }
    $("nut_go").addEventListener("click", guiTay);
    // Ô gõ mã ẩn sau nút bán nguyệt ở đáy: camera đọc mã là chính, gõ tay chỉ khi cần.
    function moGo(mo) {
        $("go_tay").hidden = !mo;
        document.body.classList.toggle("dang_go", mo);
        $("nut_mo_go").hidden = mo;
        $("nut_mo_go").setAttribute("aria-expanded", String(mo));
        if (mo) {
            $("o_ma").focus();
        }
    }
    $("nut_mo_go").addEventListener("click", () => moGo(true));
    $("nut_dong_go").addEventListener("click", () => moGo(false));
    $("o_ma").addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") {
            ev.preventDefault();
            guiTay();
        }
    });

    document.querySelector("a.thoat").addEventListener("click", (ev) => {
        if (!confirm("Đăng xuất máy quét?")) {
            ev.preventDefault();
        }
    });

    // ------------------------------------------------------------------ camera

    // Tự đọc khung hình thay cho BrowserMultiFormatReader: thử HybridBinarizer (mặc định của ZXing) rồi
    // GlobalHistogramBinarizer. Chạy thử với mã Code128 dài (mã phiếu, mã EAN-13 in thành Code128), Hybrid không
    // đọc ra còn GlobalHistogram đọc được.
    let luong = null;
    let hen = null;
    let doc = null;
    const khung = document.createElement("canvas");

    function docKhung() {
        const v = $("video");
        if (v.readyState >= 2 && v.videoWidth) {
            // Chỉ đọc dải giữa (vùng khung trắng): nhẹ hơn và ít đọc nhầm mã bên cạnh.
            const w = v.videoWidth, h = v.videoHeight;
            const cw = Math.round(w * 0.9), ch = Math.round(h * 0.6);
            khung.width = cw;
            khung.height = ch;
            const g = khung.getContext("2d", {willReadFrequently: true});
            g.drawImage(v, (w - cw) / 2, (h - ch) / 2, cw, ch, 0, 0, cw, ch);
            const nguon = new ZXing.HTMLCanvasElementLuminanceSource(khung);
            for (const B of [ZXing.HybridBinarizer, ZXing.GlobalHistogramBinarizer]) {
                try {
                    const kq = doc.decode(new ZXing.BinaryBitmap(new B(nguon)));
                    xuLyMa(kq.getText());
                    break;
                } catch (e) {
                    /* khung này không có mã */
                }
            }
        }
        hen = setTimeout(docKhung, 120);
    }

    async function batCamera() {
        const loi = $("camera_loi");
        if (!window.ZXing || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            loi.hidden = false;
            loi.textContent = window.isSecureContext
                ? "Trình duyệt không mở được camera. Gõ mã ở ô dưới cùng."
                : "Camera chỉ chạy khi mở bằng https://. Gõ mã ở ô dưới cùng.";
            return;
        }
        if (luong) {
            return;
        }
        try {
            if (!doc) {
                const goi_y = new Map();
                const F = ZXing.BarcodeFormat;
                goi_y.set(ZXing.DecodeHintType.POSSIBLE_FORMATS, [F.CODE_128, F.EAN_13, F.EAN_8, F.CODE_39, F.UPC_A, F.QR_CODE]);
                goi_y.set(ZXing.DecodeHintType.TRY_HARDER, true);
                doc = new ZXing.MultiFormatReader();
                doc.setHints(goi_y);
            }
            luong = await navigator.mediaDevices.getUserMedia({
                audio: false,
                video: {facingMode: "environment", width: {ideal: 1280}, height: {ideal: 720}},
            });
            const v = $("video");
            v.srcObject = luong;
            await v.play().catch(() => {});
            loi.hidden = true;
            clearTimeout(hen);
            docKhung();
        } catch (e) {
            luong = null;
            loi.hidden = false;
            loi.textContent =
                e && e.name === "NotAllowedError"
                    ? "Chưa cho phép dùng camera: Cài đặt › Safari › Camera › Cho phép, rồi mở lại."
                    : "Không mở được camera (" + ((e && e.message) || e) + "). Gõ mã ở ô dưới cùng.";
        }
    }
    function tatCamera() {
        clearTimeout(hen);
        if (luong) {
            luong.getTracks().forEach((t) => t.stop());
            luong = null;
        }
    }
    document.addEventListener("visibilitychange", () => (document.hidden ? tatCamera() : batCamera()));

    lam(veNha);
    batCamera();
})();
