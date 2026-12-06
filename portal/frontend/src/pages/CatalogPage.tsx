import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Link } from 'react-router';
import { api, qs } from '../api';
import { unitPrice, useCart } from '../cart-context';
import { CutoffClock, Empty, ErrorBlock, Icon, Money, Pager, Skeleton } from '../components/ui';
import { Stepper } from '../components/Stepper';
import { useDeliveryWindow } from '../delivery-window';
import { fmtNumber, fmtUom } from '../format';
import type { Page, Product } from '../types';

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
  const [text, setText] = useState('');
  const [page, setPage] = useState(1);
  const q = useDebounced(text.trim(), 300);
  const cart = useCart();
  const { window: w, now } = useDeliveryWindow();
  const total = cart.lines.reduce((s, l) => s + unitPrice(l.product, l.quantity) * l.quantity, 0);

  const res = useQuery({
    queryKey: ['products', q, page],
    queryFn: () => api.get<Page<Product>>(`/products${qs({ q, page, limit: LIMIT })}`),
    placeholderData: keepPreviousData,
  });

  return (
    <div className="page has-cartbar">
      <header className="title-row">
        <div>
          <h1>Đặt hàng</h1>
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
              <Icon name="search" size={16} />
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
            {res.data && <span className="muted num">{res.data.total} sản phẩm</span>}
          </div>
          {res.isPending ? (
            <Skeleton rows={8} />
          ) : res.isError ? (
            <ErrorBlock error={res.error} retry={() => void res.refetch()} />
          ) : !res.data.items.length ? (
            <Empty>Không có sản phẩm nào khớp “{q}”.</Empty>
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

        <aside className="rail sticky">
          <section className="panel" aria-labelledby="cart-h">
            <div className="panel-head">
              <h2 id="cart-h">Giỏ hàng</h2>
              <span className="muted num">{cart.count} mặt hàng</span>
            </div>
            {cart.count ? (
              <ul className="rows cart-mini">
                {cart.lines.map((l) => (
                  <li key={l.product.id}>
                    <span className="ellipsis">{l.product.name}</span>
                    <span className="num muted">× {fmtNumber(l.quantity)}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="muted">Chưa chọn mặt hàng nào. Bấm Thêm ở dòng sản phẩm.</p>
            )}
            <dl className="kv">
              <div className="kv-total">
                <dt>Tạm tính</dt>
                <dd>
                  <Money value={total} strong />
                </dd>
              </div>
            </dl>
            <CutoffClock window={w} now={now} compact />
            {cart.count > 0 && (
              <Link className="btn primary block" to="/cart">
                Xem giỏ và gửi đơn
              </Link>
            )}
          </section>
        </aside>
      </div>

      {cart.count > 0 && (
        <Link className="cartbar" to="/cart">
          <span>
            {cart.count} mặt hàng · <Money value={total} strong />
          </span>
          <span className="cartbar-go">Xem giỏ</span>
        </Link>
      )}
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
        <span className="ident-plain">{p.name}</span>
        {p.code && <span className="sub code">{p.code}</span>}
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
        <Stepper
          value={inCart}
          start={p.tiers[0]?.minQuantity ?? 1}
          label={p.name}
          onChange={(n) => cart.set(p, n)}
        />
      </td>
    </tr>
  );
}
