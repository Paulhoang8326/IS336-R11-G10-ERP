import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { CartContext, type CartLine, type EditingOrder } from './cart-context';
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

  const [editing, setEditing] = useState<EditingOrder | null>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(`${key}-editing`) ?? 'null') as EditingOrder | null;
    } catch {
      return null;
    }
  });

  useEffect(() => {
    sessionStorage.setItem(key, JSON.stringify(lines));
  }, [key, lines]);
  useEffect(() => {
    if (editing) sessionStorage.setItem(`${key}-editing`, JSON.stringify(editing));
    else sessionStorage.removeItem(`${key}-editing`);
  }, [key, editing]);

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
  const clear = useCallback(() => {
    setLines([]);
    setEditing(null);
  }, []);
  const startEdit = useCallback((order: EditingOrder, items: { product: Product; quantity: number }[]) => {
    setLines(items.filter((i) => i.quantity > 0));
    setEditing(order);
  }, []);

  const value = useMemo(
    () => ({ lines, editing, count: lines.length, set, setMany, remove, clear, startEdit }),
    [lines, editing, set, setMany, remove, clear, startEdit],
  );
  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}
