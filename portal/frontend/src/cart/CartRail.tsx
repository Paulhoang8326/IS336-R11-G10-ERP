import { Stepper } from '../components/Stepper';
import { Icon, Money, ProductName } from '../components/ui';
import { fmtNumber } from '../lib/format';
import { useCartSums, useOpenCartDrawer } from './context';
import { unitPrice } from './pricing';
import { Totals } from './Totals';

/** Giỏ gọn ở cột phải các trang chọn hàng: tên, số lượng, thành tiền. Chi tiết nằm trong ngăn kéo. */
export function CartRail() {
  const { cart, total, saved, units } = useCartSums();
  const openDrawer = useOpenCartDrawer();
  return (
    <aside className="rail sticky">
      <section className="card mini-cart" aria-labelledby="cart-h">
        <div className="card-head">
          <h2 id="cart-h">{cart.editing ? `Sửa đơn ${cart.editing.name}` : 'Giỏ hàng'}</h2>
          {cart.count > 0 && (
            <button type="button" className="btn text" onClick={openDrawer}>
              {cart.count} mã · {fmtNumber(units)} đv · Chi tiết
            </button>
          )}
        </div>
        {cart.count ? (
          <ul className="mini-lines">
            {cart.lines.map((l) => (
              <li key={l.product.id}>
                <ProductName name={l.product.name} className="name ellipsis" inline />
                <span className="row">
                  <Stepper small value={l.quantity} label={l.product.name} onChange={(n) => cart.set(l.product, n)} />
                  <Money value={unitPrice(l.product, l.quantity) * l.quantity} strong />
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="empty-text">Chưa chọn mặt hàng nào. Bấm Thêm ở danh sách bên trái.</p>
        )}
        {cart.count > 0 && <Totals total={total} saved={saved} />}
        {(cart.count > 0 || cart.editing) && (
          <button type="button" className="btn primary big block" onClick={openDrawer}>
            {cart.editing ? 'Xem lại và lưu đơn' : 'Xem giỏ và gửi đơn'}
          </button>
        )}
      </section>
    </aside>
  );
}

/** Thanh giỏ cố định đáy màn (máy nhỏ, điện thoại): bấm để mở ngăn kéo giỏ. */
export function CartBar() {
  const { cart, total } = useCartSums();
  const openDrawer = useOpenCartDrawer();
  if (!cart.count && !cart.editing) return null;
  return (
    <button type="button" className="cartbar" onClick={openDrawer}>
      <span>
        <span className="meta">
          {cart.editing ? `Sửa ${cart.editing.name} · ` : ''}
          {cart.count} mặt hàng
        </span>
        <Money value={total} strong />
      </span>
      <span className="go">
        {cart.editing ? 'Lưu đơn' : 'Xem giỏ'}
        <Icon name="arrow" size={16} />
      </span>
    </button>
  );
}
