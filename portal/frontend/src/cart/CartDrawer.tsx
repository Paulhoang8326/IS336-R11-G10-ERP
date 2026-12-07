import { useEffect, useRef } from 'react';
import { useNavigate } from 'react-router';
import { Stepper } from '../components/Stepper';
import { Empty, Icon, Money, ProductName, ProductThumb } from '../components/ui';
import { fmtDuration, fmtNumber, fmtUom, fmtWeekday } from '../lib/format';
import { useDeliveryWindow } from '../orders/delivery-window';
import { useCartSums } from './context';
import { unitPrice } from './pricing';
import { PriceSummary, TierTip } from './Totals';

/** Ngăn kéo giỏ hàng: trượt từ phải, phần trang còn lại tối và mờ đi. Esc, nút ✕ hoặc bấm ra ngoài để đóng. */
export function CartDrawer({ onClose }: { onClose: () => void }) {
  const { cart, ...sums } = useCartSums();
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
              {cart.count} mã hàng · {fmtNumber(sums.units)} đơn vị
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
                      <ProductName name={l.product.name} />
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
          <PriceSummary sums={sums} small />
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
