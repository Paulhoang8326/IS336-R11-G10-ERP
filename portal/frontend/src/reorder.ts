import { useMutation } from '@tanstack/react-query';
import { useNavigate } from 'react-router';
import { api } from './api';
import { useCart } from './cart-context';
import type { Reorder } from './types';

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
