import type { ReactNode } from 'react';
import { ApiError } from '../lib/api';
import { Mark } from './Logo';

/* ---------- Trạng thái tải, lỗi, trống ---------- */
export function Skeleton({ rows = 5, className }: { rows?: number; className?: string }) {
  return (
    <div className={`skeleton ${className ?? ''}`} role="status" aria-live="polite">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="skeleton-row">
          <span style={{ width: `${38 + ((i * 17) % 30)}%` }} />
          <span style={{ width: '18%' }} />
        </div>
      ))}
      <span className="sr-only">Đang tải…</span>
    </div>
  );
}

export function FullPageLoading() {
  return (
    <div className="boot" role="status" aria-live="polite">
      <Mark size={44} />
      <span className="sr-only">Đang tải…</span>
    </div>
  );
}

export function ErrorBlock({ error, retry }: { error: unknown; retry?: () => void }) {
  const msg = error instanceof ApiError || error instanceof Error ? error.message : 'Đã có lỗi xảy ra';
  return (
    <div className="error-block" role="alert">
      <span className="dot negative" aria-hidden="true" />
      <p>{msg}</p>
      {retry && (
        <button type="button" className="btn text" onClick={retry}>
          Thử lại
        </button>
      )}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>;
}
