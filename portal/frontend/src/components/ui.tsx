import { useState, type ReactNode } from 'react';
import fullUrl from '../assets/logo-full.webp';
import markUrl from '../assets/logo-mark.webp';
import { ApiError } from '../api';
import { fmtAmount, fmtDuration, fmtNumber, fmtUom, fmtWeekday } from '../format';
import { STEPS, stepOf } from '../status';
import { cutoffProgress } from '../delivery-window';
import { specsOf, splitName } from '../product-name';
import type { DeliveryWindow, OrderStatus, OrderStatusCode, Product } from '../types';

/* ---------- Logo Phan Lâm: chữ PL có xe tải (thanh trên), bản đầy đủ có tên (trang đăng nhập) ---------- */
export function Mark({ size = 34 }: { size?: number }) {
  return <img className="logo-mark" src={markUrl} alt="" height={size} style={{ height: size }} />;
}

export function LogoFull() {
  return <img className="logo-full" src={fullUrl} alt="Nhà phân phối Phan Lâm" width={220} />;
}

/* ---------- Icon nét 1.5px, 20px ---------- */
const paths: Record<string, ReactNode> = {
  orders: (
    <>
      <path d="M6 3.5h8l3 3V16.5H6z" />
      <path d="M9 9h5M9 12h5M9 6h2" />
    </>
  ),
  catalog: (
    <>
      <path d="M3.5 7.5h13l-1.2 9h-10.6z" />
      <path d="M7 7.5V6a3 3 0 0 1 6 0v1.5" />
    </>
  ),
  cart: (
    <>
      <path d="M2.5 3.5h2.2l1.9 9.5h8.6l1.6-6.5H5.6" />
      <circle cx="8" cy="16" r="1.2" />
      <circle cx="14" cy="16" r="1.2" />
    </>
  ),
  debt: (
    <>
      <rect x="3" y="5" width="14" height="10.5" rx="1.5" />
      <path d="M3 8.5h14M6 12.5h3" />
    </>
  ),
  logout: (
    <>
      <path d="M8 4H4.5v12H8" />
      <path d="M12 6.5 15.5 10 12 13.5M15.5 10H8" />
    </>
  ),
  download: (
    <>
      <path d="M10 3.5v9M6.5 9 10 12.5 13.5 9" />
      <path d="M4 15.5h12" />
    </>
  ),
  back: <path d="M12 4.5 6.5 10l5.5 5.5" />,
  search: (
    <>
      <circle cx="9" cy="9" r="5" />
      <path d="m13 13 3.5 3.5" />
    </>
  ),
  quick: <path d="M11 2.5 4.5 11h5l-1 6.5L15.5 9h-5z" />,
  user: (
    <>
      <circle cx="10" cy="7" r="3.2" />
      <path d="M3.8 16.5a6.4 6.4 0 0 1 12.4 0" />
    </>
  ),
  edit: (
    <>
      <path d="M12.5 4.5 15.5 7.5 7.5 15.5H4.5V12.5z" />
      <path d="M11 6l3 3" />
    </>
  ),
  trash: <path d="M3.5 5.5h13M8 9v5M12 9v5M5 5.5l.8 11h8.4l.8-11M7.5 5.5V3.5h5v2" />,
  close: <path d="M5 5l10 10M15 5 5 15" />,
  arrow: <path d="M4 10h12M11 5l5 5-5 5" />,
  chevron: <path d="m8 5 5 5-5 5" />,
  alert: (
    <>
      <circle cx="10" cy="10" r="7" />
      <path d="M10 6.5v4.5M10 13.5v.5" />
    </>
  ),
  repeat: (
    <>
      <path d="M4 9.5a6 6 0 0 1 10.5-4l1.5 1.5" />
      <path d="M16 3.5V7h-3.5" />
      <path d="M16 10.5a6 6 0 0 1-10.5 4L4 13" />
      <path d="M4 16.5V13h3.5" />
    </>
  ),
};

/* ---------- Ảnh sản phẩm ---------- */
const TINTS = ['#fbe7d3', '#e3efd9', '#dfeaf5', '#f6e0e4', '#efe6d0', '#e4e1f3', '#d9eeea', '#f4ecc8'];

/** Chữ đầu của hai từ đầu tên: "Nước Mắm Nhỉ..." → "NM". */
function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter((w) => /^[\p{L}\p{N}]/u.test(w))
    .slice(0, 2)
    .map((w) => w[0])
    .join('')
    .toUpperCase();
}

/** Ảnh sản phẩm từ Odoo; chưa có thì dùng ảnh tĩnh theo mã hàng, không có nữa mới hiện ô chữ đầu tên. */
export function ProductThumb({ product, size = 48 }: { product: Product; size?: number }) {
  const src = product.image ?? (product.code ? `/products/${encodeURIComponent(product.code)}.webp` : null);
  const [failedSrc, setFailedSrc] = useState<string | null>(null);
  const style = { width: size, height: size };
  if (src && failedSrc !== src) {
    return (
      <img
        className="thumb"
        src={src}
        alt=""
        width={size}
        height={size}
        loading="lazy"
        style={style}
        onError={() => setFailedSrc(src)}
      />
    );
  }
  const tint = TINTS[(product.category?.id ?? 0) % TINTS.length];
  return (
    <span className="thumb thumb-empty" style={{ ...style, background: tint, fontSize: Math.round(size * 0.32) }} aria-hidden="true">
      {initials(splitName(product.name).title)}
    </span>
  );
}

/**
 * Tên hàng đã tách quy cách: tên in đậm, dung tích, lốc và số mỗi thùng thành nhãn riêng bên dưới. inline: thông số
 * thành một dòng chữ nhỏ (giỏ thu gọn). Tên gốc đầy đủ nằm trong title khi rê chuột.
 */
export function ProductName({ name, inline = false, className = 'ident-plain' }: { name: string; inline?: boolean; className?: string }) {
  const p = splitName(name);
  const specs = specsOf(p);
  return (
    <>
      <span className={className} title={name}>
        {p.title}
      </span>
      {specs.length > 0 &&
        (inline ? (
          <span className="specs-inline">{specs.join(' · ')}</span>
        ) : (
          <span className="specs" aria-label={`Quy cách: ${specs.join(', ')}`}>
            {specs.map((s, i) => (
              <span key={s} className={i === 0 && p.size ? 'spec size' : 'spec'}>
                {s}
              </span>
            ))}
          </span>
        ))}
    </>
  );
}

/**
 * Tình trạng tồn: chỉ nói khi còn ít hoặc hết; còn nhiều thì không chiếm chỗ. want: số lượng khách đang chọn, để báo
 * khi vượt số còn trong kho.
 */
export function StockNote({ product, want = 0 }: { product: Product; want?: number }) {
  const s = product.stock;
  if (!s || s.status === 'in') return null;
  if (s.status === 'out') return <span className="stock out">Hết hàng, NVKD sẽ báo ngày có lại</span>;
  const q = s.quantity ?? 0;
  const unit = fmtUom(product.uom);
  if (want > q) return <span className="stock out">Kho chỉ còn {fmtNumber(q)} {unit}, phần thiếu NVKD sẽ báo lại</span>;
  return (
    <span className="stock low">
      Còn ít: {fmtNumber(q)} {unit}
    </span>
  );
}

export function Icon({ name, size = 18 }: { name: keyof typeof paths | string; size?: number }) {
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 20 20" aria-hidden="true">
      {paths[name]}
    </svg>
  );
}

/* ---------- Tiền: số in đậm, ₫ xám ---------- */
export function Money({ value, strong }: { value: number; strong?: boolean }) {
  return (
    <span className={strong ? 'money strong' : 'money'}>
      {fmtAmount(value)}
      <span className="unit"> ₫</span>
    </span>
  );
}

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

export function Pager({
  page,
  limit,
  total,
  noun,
  onPage,
}: {
  page: number;
  limit: number;
  total: number;
  noun: string;
  onPage: (p: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / limit));
  const from = total ? (page - 1) * limit + 1 : 0;
  const to = Math.min(total, page * limit);
  return (
    <nav className="pager" aria-label="Phân trang">
      <span className="muted num">
        {from}–{to} trong {total} {noun}
      </span>
      {pages > 1 && (
        <span className="pager-buttons">
          <button type="button" className="btn secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>
            Trước
          </button>
          <button type="button" className="btn secondary" disabled={page >= pages} onClick={() => onPage(page + 1)}>
            Sau
          </button>
        </span>
      )}
    </nav>
  );
}
