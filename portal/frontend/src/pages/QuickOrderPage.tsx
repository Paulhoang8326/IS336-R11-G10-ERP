import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router';
import { api, qs } from '../lib/api';
import { useCart } from '../cart/context';
import { unitPrice } from '../cart/pricing';
import { CartBar, CartRail } from '../cart/CartRail';
import { Stepper } from '../components/Stepper';
import { Empty, ErrorBlock, Icon, Money, ProductName, ProductThumb, Skeleton, StatusPill, StockNote } from '../components/ui';
import { fmtDate, fmtNumber, fmtUom } from '../lib/format';
import { useReorder } from '../orders/actions';
import { useMe } from '../lib/session';
import type { Category, FrequentProduct, OrderSummary, Page } from '../types';

/**
 * Trang đầu: đặt hàng lặp lại. Khách sỉ đặt gần như cùng danh sách mỗi tuần, nên trang này đưa sẵn
 * hàng hay mua (số lượng lần trước) và nút đặt lại đơn gần đây; catalog chỉ để tìm thêm.
 */
export function QuickOrderPage() {
  const me = useMe().data;
  const cart = useCart();
  const frequent = useQuery({ queryKey: ['frequent'], queryFn: () => api.get<FrequentProduct[]>('/products/frequent') });
  const recent = useQuery({
    queryKey: ['orders', 'recent'],
    queryFn: () => api.get<Page<OrderSummary>>(`/orders${qs({ page: 1, limit: 3 })}`),
  });
  const cats = useQuery({ queryKey: ['categories'], queryFn: () => api.get<Category[]>('/products/categories') });
  const reorder = useReorder();

  const notInCart = (frequent.data ?? []).filter((f) => !cart.lines.some((l) => l.product.id === f.product.id));
  const name = me?.contactName || me?.customer.name;

  const allIn = !!frequent.data?.length && !notInCart.length;
  return (
    <div className="page has-cartbar">
      <div className="split">
        <div className="main">
          <section className="section" aria-labelledby="freq-h">
            <p className="eyebrow">Chào {name}</p>
            <div className="section-head big">
              <h1 id="freq-h">Hàng bạn hay đặt</h1>
              {notInCart.length > 0 && frequent.data && frequent.data.length > 1 && (
                <button
                  type="button"
                  className="btn secondary"
                  onClick={() => cart.setMany(notInCart.map((f) => ({ product: f.product, quantity: f.lastQuantity })))}
                >
                  {notInCart.length === frequent.data.length ? `Thêm cả ${notInCart.length} món` : `Thêm ${notInCart.length} món còn lại`}
                </button>
              )}
              {allIn && <span className="muted">Đã có hết trong giỏ</span>}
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
              <table className="table stack">
                <thead>
                  <tr>
                    <th>Mặt hàng · số lượng lần trước</th>
                    <th className="num hide-sm">Đơn giá</th>
                    <th className="qty-col">Số lượng</th>
                    <th className="num">Thành tiền</th>
                  </tr>
                </thead>
                <tbody>
                  {frequent.data.map((f) => (
                    <FrequentRow key={f.product.id} f={f} />
                  ))}
                </tbody>
              </table>
            )}
          </section>

          <section className="section" aria-labelledby="recent-h">
            <div className="section-head">
              <h2 id="recent-h">Đặt lại đơn cũ</h2>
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
                      <span className="ident">{o.name}</span>
                      <StatusPill status={o.status} />
                      <span className="muted">
                        {fmtDate(o.dateOrder)} · <Money value={o.amountTotal} />
                      </span>
                    </Link>
                    <button
                      type="button"
                      className="btn secondary"
                      disabled={reorder.isPending}
                      onClick={() => reorder.mutate({ id: o.id, name: o.name })}
                    >
                      <Icon name="repeat" size={16} />
                      {reorder.isPending && reorder.variables?.id === o.id ? 'Đang thêm…' : 'Đặt lại đơn này'}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="section" aria-labelledby="cats-h">
            <h2 id="cats-h" style={{ marginBottom: 14 }}>
              Tìm thêm theo danh mục
            </h2>
            {cats.isPending ? (
              <Skeleton rows={2} />
            ) : cats.isError ? (
              <ErrorBlock error={cats.error} retry={() => void cats.refetch()} />
            ) : (
              <div className="chips">
                {cats.data.map((c) => (
                  <Link key={c.id} to={`/catalog?category=${c.id}`}>
                    {c.name} <span className="n">{c.count}</span>
                  </Link>
                ))}
                <Link to="/catalog" className="all">
                  Tất cả sản phẩm <Icon name="arrow" size={16} />
                </Link>
              </div>
            )}
          </section>
        </div>

        <CartRail />
      </div>
      <CartBar />
    </div>
  );
}

function FrequentRow({ f }: { f: FrequentProduct }) {
  const cart = useCart();
  const p = f.product;
  const inCart = cart.lines.find((l) => l.product.id === p.id)?.quantity ?? 0;
  const price = unitPrice(p, inCart || f.lastQuantity);
  const unit = fmtUom(p.uom);
  return (
    <tr className={inCart ? 'selected' : undefined}>
      <td className="c-top">
        <span className="product-cell">
          <ProductThumb product={p} size={48} />
          <span>
            <ProductName name={p.name} />
            <span className="sub">
              {p.code && <span className="code">{p.code} · </span>}
              lần trước {fmtNumber(f.lastQuantity)} {unit}
              <span className="hide-sm"> · {f.orders} đơn</span>
            </span>
            <StockNote product={p} want={inCart} />
          </span>
        </span>
      </td>
      <td className="num hide-sm">
        <Money value={price} />
      </td>
      <td className="qty-col c-left2">
        <Stepper
          value={inCart}
          start={f.lastQuantity}
          addLabel={`Thêm ${fmtNumber(f.lastQuantity)}`}
          label={p.name}
          onChange={(n) => cart.set(p, n)}
        />
      </td>
      <td className={inCart ? 'num c-right2' : 'num c-right2 zero'}>{inCart ? <Money value={price * inCart} strong /> : '—'}</td>
    </tr>
  );
}
