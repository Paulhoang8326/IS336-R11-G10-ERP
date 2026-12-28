import type { OrderStatus } from '../types';

const TZ = 'Asia/Ho_Chi_Minh';
const money = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 0 });
const number = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 3 });
const date = new Intl.DateTimeFormat('vi-VN', { timeZone: TZ, day: '2-digit', month: '2-digit', year: 'numeric' });
const time = new Intl.DateTimeFormat('vi-VN', { timeZone: TZ, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
const WEEKDAYS = ['Chủ nhật', 'Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy'];

/** 1.234.567 ₫ (số tiền không lẻ, đơn vị viết sau). */
export const fmtMoney = (n: number) => `${money.format(n)} ₫`;
/** Chỉ phần số, để đơn vị ₫ đặt riêng màu xám. */
export const fmtAmount = (n: number) => money.format(n);
export const fmtNumber = (n: number) => number.format(n);

/** ISO datetime (UTC) -> dd/mm/yyyy giờ Việt Nam. */
export function fmtDate(iso: string | null): string {
  return iso ? date.format(new Date(iso)) : '—';
}

/** ISO datetime -> "08:00 29/10/2026". */
export function fmtDateTime(iso: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  return `${time.format(d)} ${date.format(d)}`;
}

/** Ngày thuần YYYY-MM-DD -> dd/mm/yyyy. */
export function fmtDay(day: string | null): string {
  if (!day) return '—';
  const [y, m, d] = day.split('-');
  return `${d}/${m}/${y}`;
}

/** Ngày thuần YYYY-MM-DD -> "Thứ Hai 07/12". */
export function fmtWeekday(day: string): string {
  const [y, m, d] = day.split('-').map(Number);
  const wd = new Date(Date.UTC(y, m - 1, d)).getUTCDay();
  return `${WEEKDAYS[wd]} ${String(d).padStart(2, '0')}/${String(m).padStart(2, '0')}`;
}

/** Đơn vị tính của Odoo -> chữ ngắn tiếng Việt. */
export function fmtUom(uom: string | null): string {
  if (!uom) return 'đv';
  const map: Record<string, string> = { Units: 'đv', Unit: 'đv', kg: 'kg', g: 'g', L: 'lít', Liters: 'lít', Dozens: 'tá' };
  return map[uom] ?? uom;
}

/** "[NCC01-0128] Bột ngọt Meizan 1kg (12)" -> { code: "NCC01-0128", name: "Bột ngọt Meizan 1kg (12)" }. */
export function splitCode(text: string): { code: string | null; name: string } {
  const m = /^\[([^\]]+)\]\s*(.*)$/s.exec(text);
  return m ? { code: m[1], name: m[2] } : { code: null, name: text };
}

/** "Xe XE03 · điểm 2/3 · 07/12/2026", chỉ khi hàng đã lên xe: đơn đang soạn cũng có thể đã được xếp chuyến. */
export function deliveryText(s: OrderStatus): string | null {
  const d = s.delivery;
  if (!d || s.code !== 'delivering') return null;
  return [`Xe ${d.vehicle}`, `điểm ${d.stop}/${d.stops}`, d.date ? fmtDay(d.date) : null].filter(Boolean).join(' · ');
}

/** Số tháng còn lại tới hạn dùng, tính từ hôm nay (làm tròn xuống); null khi không có hạn. */
export function monthsLeft(iso: string | null, now = new Date()): number | null {
  if (!iso) return null;
  const e = new Date(iso);
  return (e.getUTCFullYear() - now.getUTCFullYear()) * 12 + (e.getUTCMonth() - now.getUTCMonth()) - (e.getUTCDate() < now.getUTCDate() ? 1 : 0);
}

/** "2 giờ 13 phút" từ số mili giây. */
export function fmtDuration(ms: number): string {
  const min = Math.max(0, Math.floor(ms / 60_000));
  const h = Math.floor(min / 60);
  const m = min % 60;
  if (h >= 24) return `${Math.floor(h / 24)} ngày ${h % 24} giờ`;
  return h ? `${h} giờ ${m} phút` : `${m} phút`;
}
