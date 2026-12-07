import { STEPS, stepOf } from '../lib/status';
import type { OrderStatus, OrderStatusCode } from '../types';

/* ---------- Trạng thái đơn ---------- */
const PILL: Record<OrderStatusCode, string> = {
  pending: 'warning',
  confirmed: 'neutral',
  preparing: 'neutral',
  delivering: 'brand',
  delivered: 'positive',
  partially_delivered: 'warning',
  cancelled: 'neutral',
};

export function StatusPill({ status }: { status: OrderStatus }) {
  return <span className={`pill ${PILL[status.code]}`}>{status.label}</span>;
}

/** Thanh tiến độ 5 đoạn trong dòng danh sách. */
export function MiniTrack({ code }: { code: OrderStatusCode }) {
  const at = stepOf(code);
  if (at < 0) return <span className="minitrack cancelled" aria-hidden="true" />;
  return (
    <span className="minitrack" aria-hidden="true">
      {STEPS.map((s, i) => (
        <i key={s} className={i <= at ? 'on' : undefined} />
      ))}
    </span>
  );
}
