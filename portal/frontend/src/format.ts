import type { OrderStatus } from './types';

const TZ = 'Asia/Ho_Chi_Minh';
const money = new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND', maximumFractionDigits: 0 });
const number = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 3 });
const date = new Intl.DateTimeFormat('vi-VN', { timeZone: TZ, day: '2-digit', month: '2-digit', year: 'numeric' });
const dateTime = new Intl.DateTimeFormat('vi-VN', {
  timeZone: TZ,
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
});

export const fmtMoney = (n: number) => money.format(n);
export const fmtNumber = (n: number) => number.format(n);

/** ISO datetime (UTC) -> ngày theo giờ Việt Nam. */
export function fmtDate(iso: string | null): string {
  return iso ? date.format(new Date(iso)) : '—';
}

export function fmtDateTime(iso: string | null): string {
  return iso ? dateTime.format(new Date(iso)) : '—';
}

/** Ngày thuần YYYY-MM-DD (không múi giờ) -> dd/mm/yyyy. */
export function fmtDay(day: string | null): string {
  if (!day) return '—';
  const [y, m, d] = day.split('-');
  return `${d}/${m}/${y}`;
}

/** "Xe XE03 · điểm 2/3 · 07/12/2026" */
export function deliveryText(s: OrderStatus): string | null {
  const d = s.delivery;
  if (!d) return null;
  const ngay = d.date ? d.date.split('-').reverse().join('/') : null;
  return [`Xe ${d.vehicle}`, `điểm ${d.stop}/${d.stops}`, ngay].filter(Boolean).join(' · ');
}
