import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router';
import { api, qs } from '../api';
import { unitPrice, useCart } from '../cart-context';
import { CartBar, CartRail } from '../components/CartRail';
import { Stepper } from '../components/Stepper';
import { Empty, ErrorBlock, Icon, Money, ProductThumb, Skeleton, StatusPill, StockNote } from '../components/ui';
import { useDeliveryWindow } from '../delivery-window';
import { fmtDate, fmtNumber, fmtUom, fmtWeekday } from '../format';
import { useReorder } from '../reorder';
import { useMe } from '../session';
import type { Category, FrequentProduct, OrderSummary, Page } from '../types';

/**
 * Trang đầu: đặt hàng lặp lại. Khách sỉ đặt gần như cùng danh sách mỗi tuần, nên trang này đưa sẵn
 * hàng hay mua (số lượng lần trước) và nút đặt lại đơn gần đây; catalog chỉ để tìm thêm.
 */
export function QuickOrderPage() {
  const me = useMe().data;
  const cart = useCart();
  const { window: w } = useDeliveryWindow();
  const frequent = useQuery({ queryKey: ['frequent'], queryFn: () => api.get<FrequentProduct[]>('/products/frequent') });
  const recent = useQuery({
    queryKey: ['orders', 'recent'],
    queryFn: () => api.get<Page<OrderSummary>>(`/orders${qs({ page: 1, limit: 3 })}`),
  });
  const cats = useQuery({ queryKey: ['categories'], queryFn: () => api.get<Category[]>('/products/categories') });
  const reorder = useReorder();

  const notInCart = (frequent.data ?? []).filter((f) => !cart.lines.some((l) => l.product.id === f.product.id));
  const name = me?.contactName || me?.customer.name;

  return (
    <div className="page has-cartbar">
      <header className="title-row">
        <div>
          <h1>Chào {name}</h1>
          <p className="subline">
            {w
              ? `Đặt ${w.beforeCutoff ? `trước ${w.cutoff} hôm nay` : 'bây giờ'}, giao ${fmtWeekday(w.deliveryDate)}.`
              : ' '}
          </p>
        </div>
        <Link className="btn secondary hide-sm" to="/catalog">
          <Icon name="search" size={16} />
          Tìm sản phẩm
        </Link>
      </header>

      <div className="split">
        <div className="col-stack">
          <section className="panel" aria-labelledby="freq-h">
            <div className="panel-head">
              <div>
                <h2 id="freq-h">Hàng bạn hay đặt</h2>
                <p className="muted small">Bấm Thêm là bỏ vào giỏ đúng số lượng lần trước.</p>
              </div>
              {notInCart.length > 1 && (
                <button
                  type="button"
                  className="btn secondary"
                  onClick={() => cart.setMany(notInCart.map((f) => ({ product: f.product, quantity: f.lastQuantity })))}
                >
                  Thêm cả {notInCart.length} món
                </button>
              )}
            </div>
            {frequent.isPending ? (
              <Skeleton rows={4} />
            ) : frequent.isError ? (
              <ErrorBlock error={frequent.error} retry={() => void frequent.refetch()} />
            ) : !frequent.data.length ? (
              <Empty>
                Bạn chưa đặt đơn nào trong 6 tháng qua. <Link to="/catalog">Chọn hàng trong danh mục</Link>
              </Empty>
            ) : (
              <ul className="pcards">
                {frequent.data.map((f) => (
                  <FrequentCard key={f.product.id} f={f} />
                ))}
              </ul>
            )}
          </section>

          <section className="panel" aria-labelledby="recent-h">
            <div className="panel-head">
              <h2 id="recent-h">Đặt lại đơn gần đây</h2>
              <Link to="/orders" className="link">
                Tất cả đơn
              </Link>
            </div>
            {reorder.isError && <ErrorBlock error={reorder.error} />}
            {recent.isPending ? (
              <Skeleton rows={3} />
            ) : recent.isError ? (
              <ErrorBlock error={recent.error} retry={() => void recent.refetch()} />
            ) : !recent.data.items.length ? (
              <Empty>Chưa có đơn nào.</Empty>
            ) : (
              <ul className="reorders">
                {recent.data.items.map((o) => (
                  <li key={o.id}>
                    <Link to={`/orders/${o.id}`} className="reorder-main">
                      <span className="reorder-name">
                        <strong className="code">{o.name}</strong>
                        <StatusPill status={o.status} />
                      </span>
                      <span className="muted">
                        Đặt {fmtDate(o.dateOrder)} · <Money value={o.amountTotal} />
                      </span>
                    </Link>
                    <button
                      type="button"
                      className="btn secondary"
                      disabled={reorder.isPending}
                      onClick={() => reorder.mutate({ id: o.id, name: o.name })}
                    >
                      <Icon name="repeat" size={16} />
                      {reorder.isPending && reorder.variables?.id === o.id ? 'Đang thêm…' : 'Đặt lại'}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="panel" aria-labelledby="cats-h">
            <div className="panel-head">
              <h2 id="cats-h">Danh mục</h2>
            </div>
            {cats.isPending ? (
              <Skeleton rows={2} />
            ) : cats.isError ? (
              <ErrorBlock error={cats.error} retry={() => void cats.refetch()} />
            ) : (
              <ul className="cat-grid">
                {cats.data.map((c) => (
                  <li key={c.id}>
                    <Link to={`/catalog?category=${c.id}`}>
                      <span>{c.name}</span>
                      <span className="muted num">{c.count}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>

        <CartRail />
      </div>
      <CartBar />
    </div>
  );
}

function FrequentCard({ f }: { f: FrequentProduct }) {
  const cart = useCart();
  const p = f.product;
  const inCart = cart.lines.find((l) => l.product.id === p.id)?.quantity ?? 0;
  const price = unitPrice(p, inCart || f.lastQuantity);
  return (
    <li className={`pcard ${inCart ? 'selected' : ''}`}>
      <ProductThumb product={p} size={56} />
      <div className="pcard-body">
        <span className="pcard-name">{p.name}</span>
        <span className="pcard-price">
          <Money value={price} />
          <span className="unit">/{fmtUom(p.uom)}</span>
        </span>
        <span className="muted small">
          Lần trước {fmtNumber(f.lastQuantity)} {fmtUom(p.uom)} · {f.orders} đơn
        </span>
        <StockNote product={p} want={inCart} />
      </div>
      <Stepper
        value={inCart}
        start={f.lastQuantity}
        addLabel={`Thêm ${fmtNumber(f.lastQuantity)}`}
        label={p.name}
        onChange={(n) => cart.set(p, n)}
      />
    </li>
  );
}
