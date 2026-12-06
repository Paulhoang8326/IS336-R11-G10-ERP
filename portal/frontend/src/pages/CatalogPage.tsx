import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router';
import { api, qs } from '../api';
import { unitPrice, useCart } from '../cart-context';
import { CartBar, CartRail } from '../components/CartRail';
import { Empty, ErrorBlock, Icon, Money, Pager, ProductThumb, Skeleton, StockNote } from '../components/ui';
import { Stepper } from '../components/Stepper';
import { fmtNumber, fmtUom } from '../format';
import type { Category, Page, Product } from '../types';

const LIMIT = 20;

function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

export function CatalogPage() {
  const [params, setParams] = useSearchParams();
  const category = Number(params.get('category')) || undefined;
  const [text, setText] = useState('');
  const [page, setPage] = useState(1);
  const q = useDebounced(text.trim(), 300);

  const cats = useQuery({ queryKey: ['categories'], queryFn: () => api.get<Category[]>('/products/categories') });
  const res = useQuery({
    queryKey: ['products', q, category, page],
    queryFn: () => api.get<Page<Product>>(`/products${qs({ q, category, page, limit: LIMIT })}`),
    placeholderData: keepPreviousData,
  });
  const catName = cats.data?.find((c) => c.id === category)?.name;
  // Danh mục đang chọn có thể nằm ngoài khung cuộn ngang (điện thoại): cuộn nó vào giữa.
  const chips = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = chips.current?.querySelector<HTMLElement>('[aria-pressed="true"]');
    const box = chips.current;
    if (el && box) box.scrollLeft = el.offsetLeft - (box.clientWidth - el.offsetWidth) / 2;
  }, [category, cats.data]);

  const pick = (id?: number) => {
    setPage(1);
    setParams(id ? { category: String(id) } : {}, { replace: true });
  };

  return (
    <div className="page has-cartbar">
      <header className="title-row">
        <div>
          <h1>Sản phẩm</h1>
          <p className="subline">Giá theo bảng giá của bạn. Nhân viên kinh doanh duyệt đơn trước khi giao.</p>
        </div>
      </header>

      <div className="split">
        <section className="panel" aria-labelledby="products-h">
          <div className="panel-head toolbar">
            <h2 id="products-h" className="sr-only">
              Sản phẩm
            </h2>
            <label className="search">
              <Icon name="search" size={18} />
              <input
                type="search"
                placeholder="Tìm theo tên hoặc mã"
                value={text}
                onChange={(e) => {
                  setText(e.target.value);
                  setPage(1);
                }}
                aria-label="Tìm sản phẩm"
              />
            </label>
            {res.data && (
              <span className="muted num">
                {res.data.total} sản phẩm{catName ? ` trong ${catName}` : ''}
              </span>
            )}
          </div>

          {cats.data && (
            <div className="chips" ref={chips} role="group" aria-label="Lọc theo danh mục">
              <button type="button" aria-pressed={!category} onClick={() => pick()}>
                Tất cả
              </button>
              {cats.data.map((c) => (
                <button key={c.id} type="button" aria-pressed={category === c.id} onClick={() => pick(c.id)}>
                  {c.name}
                </button>
              ))}
            </div>
          )}

          {res.isPending ? (
            <Skeleton rows={8} />
          ) : res.isError ? (
            <ErrorBlock error={res.error} retry={() => void res.refetch()} />
          ) : !res.data.items.length ? (
            <Empty>{q ? `Không có sản phẩm nào khớp “${q}”.` : 'Danh mục này chưa có sản phẩm.'}</Empty>
          ) : (
            <>
              <table className="table stack products-table">
                <thead>
                  <tr>
                    <th>Sản phẩm</th>
                    <th className="num">Giá</th>
                    <th className="qty-col">Số lượng</th>
                  </tr>
                </thead>
                <tbody>
                  {res.data.items.map((p) => (
                    <ProductRow key={p.id} product={p} />
                  ))}
                </tbody>
              </table>
              <Pager page={page} limit={res.data.limit} total={res.data.total} noun="sản phẩm" onPage={setPage} />
            </>
          )}
        </section>

        <CartRail />
      </div>
      <CartBar />
    </div>
  );
}

function ProductRow({ product: p }: { product: Product }) {
  const cart = useCart();
  const inCart = cart.lines.find((l) => l.product.id === p.id)?.quantity ?? 0;
  const price = unitPrice(p, inCart || 1);
  return (
    <tr className={inCart ? 'selected' : undefined}>
      <td className="c-top">
        <span className="product-cell">
          <ProductThumb product={p} size={48} />
          <span>
            <span className="ident-plain">{p.name}</span>
            <span className="sub">
              {p.category?.name}
              {p.code && <span className="code"> · {p.code}</span>}
            </span>
            <StockNote product={p} want={inCart} />
          </span>
        </span>
      </td>
      <td className="num c-left2">
        <span className="price">
          <Money value={price} />
          <span className="unit">/{fmtUom(p.uom)}</span>
        </span>
        {p.tiers.map((t) => (
          <span key={t.minQuantity} className={`sub tier ${inCart >= t.minQuantity ? 'reached' : ''}`}>
            từ {fmtNumber(t.minQuantity)}: {fmtNumber(t.price)} ₫
          </span>
        ))}
      </td>
      <td className="qty-col c-right2">
        <Stepper value={inCart} start={p.tiers[0]?.minQuantity ?? 1} label={p.name} onChange={(n) => cart.set(p, n)} />
      </td>
    </tr>
  );
}
