import { fmtAmount } from '../lib/format';

/* ---------- Tiền: số in đậm, ₫ xám ---------- */
export function Money({ value, strong }: { value: number; strong?: boolean }) {
  return (
    <span className={strong ? 'money strong' : 'money'}>
      {fmtAmount(value)}
      <span className="unit"> ₫</span>
    </span>
  );
}
