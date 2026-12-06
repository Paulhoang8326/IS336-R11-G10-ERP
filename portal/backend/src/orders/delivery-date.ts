import { ymd, zonedParts, zonedToUtc } from '../common/dates';

/**
 * Ngày giao cam kết cho đơn đặt lúc `now`: trước giờ chốt (theo múi giờ `tz`) thì giao ngày mai, từ giờ chốt
 * trở đi thì ngày kia. Trả ngày địa phương và thời điểm UTC của `deliveryHour` giờ ngày đó (commitment_date).
 */
export function commitmentDate(now: Date, cutoff: string, tz: string, deliveryHour: number) {
  const [ch, cm] = cutoff.split(':').map(Number);
  const p = zonedParts(now, tz);
  const truocGioChot = p.h * 60 + p.min < ch * 60 + cm;
  const ngay = new Date(Date.UTC(p.y, p.m - 1, p.d + (truocGioChot ? 1 : 2)));
  const [y, m, d] = [ngay.getUTCFullYear(), ngay.getUTCMonth() + 1, ngay.getUTCDate()];
  return { date: ymd(y, m, d), utc: zonedToUtc(y, m, d, deliveryHour, tz), beforeCutoff: truocGioChot };
}

/**
 * Khung đặt hàng hiện tại cho giao diện: giờ chốt kế tiếp (UTC) và ngày giao của đơn đặt ngay bây giờ.
 * Trước giờ chốt: chốt lúc giờ chốt hôm nay, giao ngày mai. Từ giờ chốt: chốt lúc giờ chốt ngày mai, giao ngày kia.
 */
export function deliveryWindow(now: Date, cutoff: string, tz: string, deliveryHour: number) {
  const [ch, cm] = cutoff.split(':').map(Number);
  const giao = commitmentDate(now, cutoff, tz, deliveryHour);
  const p = zonedParts(now, tz);
  const ngayChot = new Date(Date.UTC(p.y, p.m - 1, p.d + (giao.beforeCutoff ? 0 : 1)));
  const cutoffAt = new Date(
    zonedToUtc(ngayChot.getUTCFullYear(), ngayChot.getUTCMonth() + 1, ngayChot.getUTCDate(), ch, tz).getTime() +
      cm * 60_000,
  );
  return { cutoff, timezone: tz, beforeCutoff: giao.beforeCutoff, deliveryDate: giao.date, cutoffAt: cutoffAt.toISOString() };
}
