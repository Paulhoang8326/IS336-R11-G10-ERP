import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Link } from 'react-router';
import { api, qs } from '../api';
import { useCart } from '../cart-context';
import { Empty, ErrorBox, Pager, Spinner } from '../components/ui';
import { fmtMoney, fmtNumber } from '../format';
import type { Page, Product } from '../types';

function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

export function CatalogPage() {
  const [text, setText] = useState('');
  const [page, setPage] = useState(1);
  const q = useDebounced(text.trim(), 300);
  const cart = useCart();

  const res = useQuery({
    queryKey: ['products', q, page],
    queryFn: () => api.get<Page<Product>>(`/products${qs({ q, page, limit: 20 })}`),
    placeholderData: keepPreviousData,
  });

  return (
    <section>
      <div className="page-head">
        <h1>Đặt hàng</h1>
        {cart.count > 0 && (
          <Link className="btn primary small" to="/cart">
            Xem giỏ ({cart.count})
          </Link>
        )}
      </div>
      <input
        className="search"
        type="search"
        placeholder="Tìm theo tên hoặc mã sản phẩm"
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          setPage(1);
        }}
        aria-label="Tìm sản phẩm"
      />
      {res.isPending ? (
        <Spinner />
      ) : res.isError ? (
        <ErrorBox error={res.error} retry={() => void res.refetch()} />
      ) : !res.data.items.length ? (
        <Empty>Không tìm thấy sản phẩm.</Empty>
      ) : (
        <>
          <ul className="list">
            {res.data.items.map((p) => (
              <ProductRow key={p.id} product={p} />
            ))}
          </ul>
          <Pager page={page} limit={res.data.limit} total={res.data.total} onPage={setPage} />
        </>
      )}
    </section>
  );
}

function ProductRow({ product: p }: { product: Product }) {
  const cart = useCart();
  const inCart = cart.lines.find((l) => l.product.id === p.id)?.quantity ?? 0;
  const [qty, setQty] = useState<string>(String(inCart || p.tiers[0]?.minQuantity || 1));
  const n = Number(qty.replace(',', '.'));
  const valid = Number.isFinite(n) && n > 0;

  return (
    <li className="card product">
      <div className="line-name">{p.name}</div>
      <div className="row-meta">
        {p.code && <span className="muted">{p.code}</span>}
        <span>
          {fmtMoney(p.listPrice)}/{p.uom ?? 'đv'}
        </span>
      </div>
      {p.tiers.length > 0 && (
        <div className="row-meta accent">
          {p.tiers.map((t) => (
            <span key={t.minQuantity}>
              Giá sỉ {fmtMoney(t.price)} từ {fmtNumber(t.minQuantity)}
            </span>
          ))}
        </div>
      )}
      <div className="add">
        <input
          type="number"
          inputMode="decimal"
          min="0"
          step="1"
          value={qty}
          onChange={(e) => setQty(e.target.value)}
          aria-label={`Số lượng ${p.name}`}
        />
        <button className="btn primary" disabled={!valid} onClick={() => cart.set(p, n)}>
          {inCart ? 'Cập nhật' : 'Thêm vào giỏ'}
        </button>
      </div>
      {inCart > 0 && <div className="muted small">Trong giỏ: {fmtNumber(inCart)}</div>}
    </li>
  );
}
