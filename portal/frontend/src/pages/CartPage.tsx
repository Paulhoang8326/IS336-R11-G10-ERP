import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { api } from '../api';
import { unitPrice, useCart } from '../cart-context';
import { Empty, ErrorBox } from '../components/ui';
import { fmtMoney, fmtNumber } from '../format';
import type { OrderDetail } from '../types';

export function CartPage() {
  const cart = useCart();
  const qc = useQueryClient();
  const nav = useNavigate();
  const [note, setNote] = useState('');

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

  if (!cart.count) {
    return (
      <section>
        <h1>Giỏ hàng</h1>
        <Empty>
          Giỏ hàng trống. <Link to="/catalog">Chọn sản phẩm</Link>
        </Empty>
      </section>
    );
  }

  const total = cart.lines.reduce((s, l) => s + unitPrice(l.product, l.quantity) * l.quantity, 0);

  return (
    <section>
      <h1>Giỏ hàng</h1>
      <ul className="list">
        {cart.lines.map((l) => (
          <li key={l.product.id} className="card line">
            <div className="line-name">{l.product.name}</div>
            <div className="add">
              <input
                type="number"
                inputMode="decimal"
                min="0"
                step="1"
                defaultValue={l.quantity}
                onBlur={(e) => {
                  const n = Number(e.target.value.replace(',', '.'));
                  if (Number.isFinite(n)) cart.set(l.product, n);
                }}
                aria-label={`Số lượng ${l.product.name}`}
              />
              <span className="muted">
                × {fmtMoney(unitPrice(l.product, l.quantity))}/{l.product.uom ?? 'đv'}
              </span>
              <button className="btn ghost small" onClick={() => cart.remove(l.product.id)}>
                Xóa
              </button>
            </div>
            <div className="row-amount">{fmtMoney(unitPrice(l.product, l.quantity) * l.quantity)}</div>
          </li>
        ))}
      </ul>

      <div className="card totals">
        <div className="grand">
          <span>Tạm tính (chưa thuế)</span>
          <span>{fmtMoney(total)}</span>
        </div>
        <p className="muted small">
          Giá tạm tính theo bảng giá hiện hành. {fmtNumber(cart.count)} mặt hàng. Giá và ngày giao chính thức do nhân
          viên kinh doanh xác nhận khi duyệt đơn.
        </p>
      </div>

      <label className="note">
        Ghi chú cho đơn (không bắt buộc)
        <textarea maxLength={1000} rows={3} value={note} onChange={(e) => setNote(e.target.value)} />
      </label>

      {submit.isError && <ErrorBox error={submit.error} />}
      <button className="btn primary block" onClick={() => submit.mutate()} disabled={submit.isPending}>
        {submit.isPending ? 'Đang gửi…' : 'Gửi đơn hàng'}
      </button>
    </section>
  );
}
