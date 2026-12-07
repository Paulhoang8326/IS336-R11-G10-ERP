import fullUrl from '../assets/logo-full.webp';
import markUrl from '../assets/logo-mark.webp';

/* ---------- Logo Phan Lâm: chữ PL có xe tải (thanh trên), bản đầy đủ có tên (trang đăng nhập) ---------- */
export function Mark({ size = 34 }: { size?: number }) {
  return <img className="logo-mark" src={markUrl} alt="" height={size} style={{ height: size }} />;
}

export function LogoFull() {
  return <img className="logo-full" src={fullUrl} alt="Nhà phân phối Phan Lâm" width={220} />;
}
