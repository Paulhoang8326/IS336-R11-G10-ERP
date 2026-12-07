import { useEffect, useRef } from 'react';
import { useNavigate } from 'react-router';
import { type CartLine, unitPrice, useCart, useCartTotal, useOpenCartDrawer } from '../cart-context';
import { useDeliveryWindow } from '../delivery-window';
import { fmtDuration, fmtNumber, fmtUom, fmtWeekday } from '../format';
import { Stepper } from './Stepper';
import { Empty, Icon, Money, ProductThumb } from './ui';

/** Tổng theo giá niêm yết, tổng theo bậc giá sỉ và tổng số đơn vị của giỏ. */
function useCartSums() {
  const cart = useCart();
  const total = useCartTotal();
  const list = cart.lines.reduce((s, l) => s + l.product.listPrice * l.quantity, 0);
  const units = cart.lines.reduce((s, l) => s + l.quantity, 0);
  return { cart, total, list, saved: Math.max(0, list - total), units };
}

function Totals({ total, saved }: { total: number; saved: number }) {
  return (
    <div className="total-box">
      <span className="label">
        Tạm tính<small>chưa gồm thuế</small>
      </span>
      <Money value={total} strong />
      {saved > 0 && (
        <span className="saved">
          Đã giảm <Money value={saved} /> nhờ giá sỉ
        </span>
      )}
    </div>
  );
}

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
                <span className="name ellipsis" title={l.product.name}>
                  {l.product.name}
                </span>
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

/** Gợi ý bậc giá: đã đạt bậc nào (tiết kiệm bao nhiêu) hoặc còn thiếu bao nhiêu để lên bậc kế tiếp. */
function TierTip({ line }: { line: CartLine }) {
  const p = line.product;
  const unit = fmtUom(p.uom);
  const next = p.tiers.find((t) => t.minQuantity > line.quantity);
  if (next) {
    return (
      <p className="tier-tip">
        Thêm {fmtNumber(next.minQuantity - line.quantity)} {unit} (đủ {fmtNumber(next.minQuantity)}) để được giá{' '}
        <Money value={next.price} />/{unit}
      </p>
    );
  }
  const price = unitPrice(p, line.quantity);
  if (price < p.listPrice) {
    return (
      <p className="tier-tip ok">
        Đã đạt giá sỉ, tiết kiệm <Money value={(p.listPrice - price) * line.quantity} />
      </p>
    );
  }
  return null;
}

/** Ngăn kéo giỏ hàng: trượt từ phải, phần trang còn lại tối và mờ đi. Esc, nút ✕ hoặc bấm ra ngoài để đóng. */
export function CartDrawer({ onClose }: { onClose: () => void }) {
  const { cart, total, list, saved, units } = useCartSums();
  const nav = useNavigate();
  const { window: w, now } = useDeliveryWindow();
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    closeRef.current?.focus();
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('keydown', onKey);
      document.body.style.overflow = overflow;
      prev?.focus();
    };
  }, [onClose]);

  return (
    <div className="drawer">
      <button type="button" className="drawer-backdrop" aria-label="Đóng giỏ hàng" tabIndex={-1} onClick={onClose} />
      <section className="drawer-panel" role="dialog" aria-modal="true" aria-labelledby="drawer-h">
        <div className="drawer-head">
          <div>
            <h2 id="drawer-h">{cart.editing ? `Sửa đơn ${cart.editing.name}` : 'Giỏ hàng'}</h2>
            <p className="muted small">
              {cart.count} mã hàng · {fmtNumber(units)} đơn vị
            </p>
          </div>
          <button ref={closeRef} type="button" className="icon-btn" aria-label="Đóng" onClick={onClose}>
            <Icon name="close" size={18} />
          </button>
        </div>

        {cart.count ? (
          <ul className="drawer-lines">
            {cart.lines.map((l) => {
              const price = unitPrice(l.product, l.quantity);
              const unit = fmtUom(l.product.uom);
              return (
                <li key={l.product.id}>
                  <div className="drawer-line">
                    <ProductThumb product={l.product} size={52} />
                    <span className="info">
                      <span className="ident-plain">{l.product.name}</span>
                      <span className="sub price">
                        {l.product.code && <span className="code">{l.product.code} · </span>}
                        {price < l.product.listPrice && (
                          <>
                            <s>
                              <Money value={l.product.listPrice} />
                            </s>{' '}
                          </>
                        )}
                        <b>
                          <Money value={price} />
                        </b>
                        /{unit}
                      </span>
                    </span>
                    <button type="button" className="icon-btn" aria-label={`Bỏ ${l.product.name} khỏi giỏ`} onClick={() => cart.remove(l.product.id)}>
                      <Icon name="trash" size={18} />
                    </button>
                  </div>
                  <div className="drawer-qty">
                    <Stepper value={l.quantity} label={l.product.name} onChange={(n) => cart.set(l.product, n)} />
                    <Money value={price * l.quantity} strong />
                  </div>
                  <TierTip line={l} />
                </li>
              );
            })}
          </ul>
        ) : (
          <div className="drawer-lines">
            <Empty>Giỏ hàng trống. Chọn hàng ở trang Đặt nhanh hoặc Sản phẩm.</Empty>
          </div>
        )}

        <div className="drawer-foot">
          {saved > 0 && (
            <dl className="kv small">
              <div>
                <dt>Theo giá niêm yết</dt>
                <dd>
                  <Money value={list} />
                </dd>
              </div>
              <div>
                <dt>Giảm theo mốc số lượng</dt>
                <dd className="positive">
                  − <Money value={saved} />
                </dd>
              </div>
            </dl>
          )}
          <Totals total={total} saved={0} />
          <div className="actions">
            <button type="button" className="btn secondary big" onClick={onClose}>
              Chọn thêm
            </button>
            <button
              type="button"
              className="btn primary big"
              disabled={!cart.count && !cart.editing}
              onClick={() => {
                onClose();
                void nav('/cart');
              }}
            >
              {cart.editing ? 'Xem lại và lưu' : 'Gửi đơn'}
            </button>
          </div>
          {w && (
            <p className="muted small" style={{ textAlign: 'center' }}>
              {w.beforeCutoff ? `Chốt ${w.cutoff} hôm nay, còn ${fmtDuration(new Date(w.cutoffAt).getTime() - now)}` : `Đã qua ${w.cutoff}`} · giao{' '}
              {fmtWeekday(w.deliveryDate)}
            </p>
          )}
        </div>
      </section>
    </div>
  );
}
