import { Link } from 'react-router';
import { useCart, useCartTotal } from '../cart-context';
import { useDeliveryWindow } from '../delivery-window';
import { fmtNumber } from '../format';
import { CutoffClock, Money } from './ui';

/** Cột giỏ hàng bên phải (màn rộng) trên các trang chọn hàng. */
export function CartRail() {
  const cart = useCart();
  const total = useCartTotal();
  const { window: w, now } = useDeliveryWindow();
  return (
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
          <p className="muted">Chưa chọn mặt hàng nào.</p>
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
  );
}

/** Thanh giỏ cố định dưới màn (máy nhỏ, điện thoại). */
export function CartBar() {
  const cart = useCart();
  const total = useCartTotal();
  if (!cart.count) return null;
  return (
    <Link className="cartbar" to="/cart">
      <span>
        {cart.count} mặt hàng · <Money value={total} strong />
      </span>
      <span className="cartbar-go">Xem giỏ</span>
    </Link>
  );
}
