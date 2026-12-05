import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { CartContext, type CartLine } from './cart-context';
import type { Product } from './types';
/** Giỏ hàng lưu trong sessionStorage theo từng khách (không chứa thông tin đăng nhập). */
export function CartProvider({ customerId, children }: { customerId: number; children: ReactNode }) {
  const key = `pl-cart-${customerId}`;
  const [lines, setLines] = useState<CartLine[]>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(key) ?? '[]') as CartLine[];
    } catch {
      return [];
    }
  });

  useEffect(() => {
    sessionStorage.setItem(key, JSON.stringify(lines));
  }, [key, lines]);

  const set = useCallback((product: Product, quantity: number) => {
    setLines((cur) => {
      const rest = cur.filter((l) => l.product.id !== product.id);
      return quantity > 0 ? [...rest, { product, quantity }] : rest;
    });
  }, []);
  const remove = useCallback((id: number) => setLines((cur) => cur.filter((l) => l.product.id !== id)), []);
  const clear = useCallback(() => setLines([]), []);

  const value = useMemo(() => ({ lines, count: lines.length, set, remove, clear }), [lines, set, remove, clear]);
  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}
