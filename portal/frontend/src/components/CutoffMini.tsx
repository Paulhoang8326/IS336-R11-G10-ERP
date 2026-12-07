import { fmtDuration, fmtWeekday } from '../lib/format';
import { cutoffProgress } from '../orders/delivery-window';
import type { DeliveryWindow } from '../types';

/* ---------- Giờ chốt đơn ---------- */
/** Khối giờ chốt nhỏ trong khung gửi đơn. */
export function CutoffMini({ window: w, now }: { window: DeliveryWindow | undefined; now: number }) {
  if (!w) {
    return (
      <div className="cutoff-mini">
        <span className="skeleton-text" />
      </div>
    );
  }
  const left = new Date(w.cutoffAt).getTime() - now;
  return (
    <div className="cutoff-mini">
      <div className="row">
        <strong>{w.beforeCutoff ? `Chốt ${w.cutoff} · còn ${fmtDuration(left)}` : `Đã qua ${w.cutoff}`}</strong>
        <span>giao {fmtWeekday(w.deliveryDate)}</span>
      </div>
      <div className="bar" aria-hidden="true">
        <i style={{ width: `${Math.round(cutoffProgress(w, now) * 100)}%` }} />
      </div>
      {!w.beforeCutoff && <p className="note">Chốt tiếp theo {w.cutoff} ngày mai, còn {fmtDuration(left)}.</p>}
    </div>
  );
}
