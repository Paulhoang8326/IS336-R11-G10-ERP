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
    // Giữ nguyên vị trí dòng khi đổi số lượng; dòng mới thêm vào cuối; 0 là bỏ.
    setLines((cur) => {
      if (quantity <= 0) return cur.filter((l) => l.product.id !== product.id);
      const i = cur.findIndex((l) => l.product.id === product.id);
      if (i < 0) return [...cur, { product, quantity }];
      return cur.map((l, j) => (j === i ? { product, quantity } : l));
    });
  }, []);
  const setMany = useCallback((items: { product: Product; quantity: number }[]) => {
    setLines((cur) => {
      const next = [...cur];
      for (const { product, quantity } of items) {
        if (quantity <= 0) continue;
        const i = next.findIndex((l) => l.product.id === product.id);
        if (i < 0) next.push({ product, quantity });
        else next[i] = { product, quantity };
      }
      return next;
    });
  }, []);
  const remove = useCallback((id: number) => setLines((cur) => cur.filter((l) => l.product.id !== id)), []);
  const clear = useCallback(() => setLines([]), []);

  const value = useMemo(
    () => ({ lines, count: lines.length, set, setMany, remove, clear }),
    [lines, set, setMany, remove, clear],
  );
  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}
