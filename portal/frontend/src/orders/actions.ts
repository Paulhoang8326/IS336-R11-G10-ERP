import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router';
import { api } from '../lib/api';
import { useCart } from '../cart/context';
import type { OrderDetail, Reorder } from '../types';

/** Đặt lại một đơn cũ: bỏ các dòng còn bán vào giỏ (giá hiện hành) rồi mở giỏ. */
export function useReorder() {
  const cart = useCart();
  const nav = useNavigate();
  return useMutation({
    mutationFn: ({ id }: { id: number; name: string }) => api.get<Reorder>(`/orders/${id}/reorder`),
    onSuccess: (r, { name }) => {
      cart.setMany(r.items);
      void nav('/cart', { state: { reordered: name, added: r.items.length, skipped: r.skipped } });
    },
  });
}

/**
 * Sửa đơn đang chờ duyệt: thay giỏ bằng hàng của đơn rồi mở giỏ ở chế độ sửa. Giỏ đang có hàng khác thì hỏi trước.
 */
export function useEditOrder() {
  const cart = useCart();
  const nav = useNavigate();
  return useMutation({
    mutationFn: async ({ id }: { id: number; name: string }) => {
      if (cart.count && cart.editing?.id !== id && !window.confirm(`Giỏ đang có ${cart.count} mặt hàng chưa gửi. Bỏ chúng để sửa đơn này?`)) {
        return null;
      }
      return api.get<Reorder>(`/orders/${id}/reorder`);
    },
    onSuccess: (r, { id, name }) => {
      if (!r) return;
      cart.startEdit({ id, name }, r.items);
      void nav('/cart', { state: { editing: name, skipped: r.skipped } });
    },
  });
}

/** Hủy đơn đang chờ duyệt, sau khi khách xác nhận. */
export function useCancelOrder() {
  const qc = useQueryClient();
  const cart = useCart();
  return useMutation({
    mutationFn: ({ id, name }: { id: number; name: string }) =>
      window.confirm(`Hủy đơn ${name}? Nhân viên kinh doanh sẽ thấy đơn đã hủy.`) ? api.post<OrderDetail>(`/orders/${id}/cancel`) : Promise.resolve(null),
    onSuccess: (o) => {
      if (!o) return;
      qc.setQueryData(['order', String(o.id)], o);
      void qc.invalidateQueries({ queryKey: ['orders'] });
      if (cart.editing?.id === o.id) cart.clear();
    },
  });
}
