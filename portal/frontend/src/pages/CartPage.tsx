import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router';
import { api } from '../api';
import { unitPrice, useCart } from '../cart-context';
import { Stepper } from '../components/Stepper';
import { CutoffClock, Empty, ErrorBlock, Money, ProductThumb } from '../components/ui';
import { useDeliveryWindow } from '../delivery-window';
import { fmtUom, fmtWeekday } from '../format';
import type { OrderDetail } from '../types';

export function CartPage() {
  const cart = useCart();
  const qc = useQueryClient();
  const nav = useNavigate();
  const [note, setNote] = useState('');
  const { window: w, now } = useDeliveryWindow();
  const re = useLocation().state as { reordered?: string; added?: number; skipped?: number } | null;

  const submit = useMutation({
    mutationFn: () =>
      api.post<OrderDetail>('/orders', {
        lines: cart.lines.map((l) => ({ productId: l.product.id, quantity: l.quantity })),
        ...(note.trim() ? { note: note.trim() } : {}),
      }),
    onSuccess: (order) => {
      cart.clear();
      void qc.invalidateQueries({ queryKey: ['orders'] });
      qc.setQueryData(['order', String(order.id)], order);
      void nav(`/orders/${order.id}`, { state: { justPlaced: true } });
    },
  });

  const rows = cart.lines.map((l) => {
    const price = unitPrice(l.product, l.quantity);
    return { ...l, price, amount: price * l.quantity };
  });
  const total = rows.reduce((s, r) => s + r.amount, 0);

  return (
    <div className="page">
      <header className="title-row">
        <div>
          <h1>Giỏ hàng</h1>
          <p className="subline">
            {cart.count
              ? `${cart.count} mặt hàng${w ? `, giao ${fmtWeekday(w.deliveryDate)} nếu gửi ${w.beforeCutoff ? `trước ${w.cutoff} hôm nay` : 'bây giờ'}` : ''}.`
              : 'Chưa có mặt hàng nào.'}
          </p>
        </div>
      </header>

      {re?.reordered && (
        <p className="notice" role="status">
          Đã bỏ {re.added} mặt hàng của đơn {re.reordered} vào giỏ, giá theo bảng giá hiện hành.
          {re.skipped ? ` ${re.skipped} mặt hàng không còn bán nên không thêm.` : ''} Sửa số lượng rồi gửi đơn.
        </p>
      )}

      <div className="split">
        <section className="panel" aria-labelledby="cart-lines-h">
          <div className="panel-head">
            <h2 id="cart-lines-h">Mặt hàng</h2>
            <Link to="/" className="link">
              Thêm hàng
            </Link>
          </div>
          {!cart.count ? (
            <Empty>
              Giỏ hàng trống. <Link to="/catalog">Chọn sản phẩm</Link>
            </Empty>
          ) : (
            <table className="table stack cart-table">
              <thead>
                <tr>
                  <th>Sản phẩm</th>
                  <th className="qty-col">Số lượng</th>
                  <th className="num">Thành tiền</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.product.id}>
                    <td className="c-top">
                      <span className="product-cell">
                        <ProductThumb product={r.product} size={44} />
                        <span className="ident-plain">{r.product.name}</span>
                      </span>
                      <span className="sub">
                        <Money value={r.price} />/{fmtUom(r.product.uom)}
                        {r.product.code ? <span className="code"> · {r.product.code}</span> : null}
                      </span>
                      <button type="button" className="btn text remove" onClick={() => cart.remove(r.product.id)}>
                        Bỏ khỏi giỏ
                      </button>
                    </td>
                    <td className="qty-col c-left2">
                      <Stepper value={r.quantity} label={r.product.name} onChange={(n) => cart.set(r.product, n)} />
                    </td>
                    <td className="num c-right2">
                      <Money value={r.amount} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <aside className="rail">
          <section className="panel" aria-labelledby="send-h">
            <div className="panel-head">
              <h2 id="send-h">Gửi đơn</h2>
            </div>
            <dl className="kv">
              <div className="kv-total">
                <dt>Tạm tính, chưa thuế</dt>
                <dd>
                  <Money value={total} strong />
                </dd>
              </div>
            </dl>
            <p className="muted small">Giá tạm tính theo bảng giá hiện hành. Giá chính thức do nhân viên kinh doanh xác nhận khi duyệt.</p>
            <CutoffClock window={w} now={now} compact />
            <label className="field">
              <span>Ghi chú cho đơn</span>
              <textarea
                maxLength={1000}
                rows={3}
                value={note}
                placeholder="Ví dụ: giao trước 9 giờ, gọi bếp trưởng khi tới"
                onChange={(e) => setNote(e.target.value)}
              />
            </label>
            {submit.isError && <ErrorBlock error={submit.error} />}
            <button
              type="button"
              className="btn primary block"
              onClick={() => submit.mutate()}
              disabled={submit.isPending || !cart.count}
            >
              {submit.isPending ? 'Đang gửi…' : 'Gửi đơn hàng'}
            </button>
          </section>
        </aside>
      </div>
    </div>
  );
}
