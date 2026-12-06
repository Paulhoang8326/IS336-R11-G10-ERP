import type { ReactNode } from 'react';
import { ApiError } from '../api';
import type { OrderStatus } from '../types';

export function Spinner({ full }: { full?: boolean }) {
  return (
    <div className={full ? 'spinner-wrap full' : 'spinner-wrap'} role="status" aria-live="polite">
      <span className="spinner" />
      <span className="sr-only">Đang tải…</span>
    </div>
  );
}

export function ErrorBox({ error, retry }: { error: unknown; retry?: () => void }) {
  const msg = error instanceof ApiError || error instanceof Error ? error.message : 'Đã có lỗi xảy ra';
  return (
    <div className="alert error" role="alert">
      <p>{msg}</p>
      {retry && (
        <button className="btn ghost" onClick={retry}>
          Thử lại
        </button>
      )}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="empty">{children}</p>;
}

export function StatusBadge({ status }: { status: OrderStatus }) {
  return <span className={`badge st-${status.code}`}>{status.label}</span>;
}

export function Pager({ page, limit, total, onPage }: { page: number; limit: number; total: number; onPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / limit));
  if (pages <= 1) return null;
  return (
    <nav className="pager" aria-label="Phân trang">
      <button className="btn ghost" disabled={page <= 1} onClick={() => onPage(page - 1)}>
        ‹ Trước
      </button>
      <span>
        Trang {page}/{pages}
      </span>
      <button className="btn ghost" disabled={page >= pages} onClick={() => onPage(page + 1)}>
        Sau ›
      </button>
    </nav>
  );
}
