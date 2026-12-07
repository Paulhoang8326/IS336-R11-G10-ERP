import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router';
import { api } from '../api';
import { unitPrice, useCart } from '../cart-context';
import { Stepper } from '../components/Stepper';
import { CutoffMini, Empty, ErrorBlock, Icon, Money, ProductThumb, StockNote } from '../components/ui';
import { useDeliveryWindow } from '../delivery-window';
import { fmtUom, fmtWeekday } from '../format';
import type { OrderDetail } from '../types';

export function CartPage() {
  const cart = useCart();
  const qc = useQueryClient();
  const nav = useNavigate();
  const [note, setNote] = useState('');
  const { window: w, now } = useDeliveryWindow();
  const re = useLocation().state as { reordered?: string; added?: number; skipped?: number; editing?: string } | null;
  const editing = cart.editing;

  const submit = useMutation({
    mutationFn: () => {
      const body = {
        lines: cart.lines.map((l) => ({ productId: l.product.id, quantity: l.quantity })),
        ...(note.trim() ? { note: note.trim() } : {}),
      };
      return editing ? api.put<OrderDetail>(`/orders/${editing.id}`, body) : api.post<OrderDetail>('/orders', body);
    },
    onSuccess: (order) => {
      cart.clear();
      void qc.invalidateQueries({ queryKey: ['orders'] });
      qc.setQueryData(['order', String(order.id)], order);
      void nav(`/orders/${order.id}`, { state: editing ? { justEdited: true } : { justPlaced: true } });
    },
  });

  function stopEditing() {
    const id = editing?.id;
    cart.clear();
    if (id) void nav(`/orders/${id}`);
  }

  const rows = cart.lines.map((l) => {
    const price = unitPrice(l.product, l.quantity);
    return { ...l, price, amount: price * l.quantity };
  });
  const total = rows.reduce((s, r) => s + r.amount, 0);
  const list = rows.reduce((s, r) => s + r.product.listPrice * r.quantity, 0);
  const saved = Math.max(0, list - total);

  return (
    <div className="page has-cartbar">
      <header className="title-row">
        <div>
          <h1>{editing ? `Sửa đơn ${editing.name}` : 'Giỏ hàng'}</h1>
          <p className="subline">
            {editing
              ? 'Đổi số lượng, bỏ hoặc thêm hàng rồi lưu. Đơn vẫn chờ nhân viên kinh doanh duyệt.'
              : cart.count
                ? `${cart.count} mặt hàng.${w ? ` Gửi ${w.beforeCutoff ? `trước ${w.cutoff} hôm nay` : 'bây giờ'} thì giao ${fmtWeekday(w.deliveryDate)}.` : ''}`
                : 'Chưa có mặt hàng nào.'}
          </p>
        </div>
      </header>

      {editing && (
        <div className="notice" role="status" style={{ display: 'flex', flexWrap: 'wrap', gap: '8px 16px', alignItems: 'center', justifyContent: 'space-between' }}>
          <span>
            Đang sửa đơn <strong>{editing.name}</strong>. Thêm hàng ở trang Đặt nhanh hoặc Sản phẩm, hàng sẽ vào đơn này.
            {re?.editing && re.skipped ? ` ${re.skipped} mặt hàng không còn bán nên đã bỏ khỏi đơn.` : ''}
          </span>
          <button type="button" className="btn text" onClick={stopEditing}>
            Thôi sửa
          </button>
        </div>
      )}

      {re?.reordered && !editing && (
        <p className="notice" role="status">
          Đã bỏ {re.added} mặt hàng của đơn {re.reordered} vào giỏ, giá theo bảng giá hiện hành.
          {re.skipped ? ` ${re.skipped} mặt hàng không còn bán nên không thêm.` : ''} Sửa số lượng rồi gửi đơn.
        </p>
      )}

      <div className="split">
        <section className="main" aria-labelledby="cart-lines-h">
          <div className="section-head">
            <h2 id="cart-lines-h">Mặt hàng</h2>
            <Link to="/" className="link">
              Thêm hàng
            </Link>
          </div>
          {!cart.count ? (
            <Empty>
              {editing ? (
                <>
                  Đơn không còn mặt hàng nào. Muốn bỏ cả đơn thì <Link to={`/orders/${editing.id}`}>hủy đơn</Link>.
                </>
              ) : (
                <>
                  Giỏ hàng trống. <Link to="/">Chọn hàng hay đặt</Link> hoặc <Link to="/catalog">tìm sản phẩm</Link>.
                </>
              )}
            </Empty>
          ) : (
            <table className="table stack cart-table">
              <thead>
                <tr>
                  <th>Sản phẩm</th>
                  <th className="qty-col">Số lượng</th>
                  <th className="num">Thành tiền</th>
                  <th className="action-col">
                    <span className="sr-only">Bỏ</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.product.id}>
                    <td className="c-top">
                      <span className="product-cell">
                        <ProductThumb product={r.product} size={52} />
                        <span>
                          <span className="ident-plain">{r.product.name}</span>
                          <span className="sub">
                            <Money value={r.price} />/{fmtUom(r.product.uom)}
                            {r.product.code ? <span className="code"> · {r.product.code}</span> : null}
                          </span>
                          <StockNote product={r.product} want={r.quantity} />
                        </span>
                      </span>
                    </td>
                    <td className="qty-col c-stepper">
                      <Stepper value={r.quantity} label={r.product.name} onChange={(n) => cart.set(r.product, n)} />
                    </td>
                    <td className="num c-amount">
                      <Money value={r.amount} strong />
                    </td>
                    <td className="action-col c-remove">
                      <button type="button" className="icon-btn" aria-label={`Bỏ ${r.product.name} khỏi giỏ`} onClick={() => cart.remove(r.product.id)}>
                        <Icon name="trash" size={18} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>

        <aside className="rail">
          <section id="send" className="card" aria-labelledby="send-h" style={{ display: 'grid', gap: 18, scrollMarginTop: 80 }}>
            <h2 id="send-h">{editing ? 'Lưu thay đổi' : 'Gửi đơn'}</h2>
            {saved > 0 && (
              <dl className="kv">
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
            <div className="total-box">
              <span className="label">
                Tạm tính<small>chưa gồm thuế</small>
              </span>
              <Money value={total} strong />
            </div>
            <p className="muted small">Nhân viên kinh doanh xác nhận giá chính thức khi duyệt đơn.</p>
            <CutoffMini window={w} now={now} />
            <label className="field">
              <span>{editing ? 'Ghi chú thêm cho NVKD' : 'Ghi chú cho đơn'}</span>
              <textarea
                maxLength={1000}
                rows={3}
                value={note}
                placeholder="Giao trước 9 giờ, gọi bếp trưởng khi tới"
                onChange={(e) => setNote(e.target.value)}
              />
            </label>
            {submit.isError && <ErrorBlock error={submit.error} />}
            <button
              type="button"
              className="btn primary big block"
              onClick={() => submit.mutate()}
              disabled={submit.isPending || !cart.count}
            >
              {submit.isPending ? (editing ? 'Đang lưu…' : 'Đang gửi…') : editing ? 'Lưu thay đổi' : 'Gửi đơn hàng'}
            </button>
          </section>
        </aside>
      </div>

      {cart.count > 0 && (
        <a href="#send" className="cartbar">
          <span>
            <span className="meta">{cart.count} mặt hàng · tạm tính</span>
            <Money value={total} strong />
          </span>
          <span className="go">
            {editing ? 'Lưu đơn' : 'Gửi đơn'}
            <Icon name="arrow" size={16} />
          </span>
        </a>
      )}
    </div>
  );
}
