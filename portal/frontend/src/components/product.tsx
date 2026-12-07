import { useState } from 'react';
import { fmtNumber, fmtUom } from '../lib/format';
import { specsOf, splitName } from '../lib/product-name';
import type { Product } from '../types';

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
