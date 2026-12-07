import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { CartContext, type CartLine, type EditingOrder } from './context';
import type { Product } from '../types';
/** Đọc JSON đã lưu trong sessionStorage; hỏng hoặc chưa có thì trả fallback. */
function stored<T>(key: string, fallback: T): T {
  try {
    const raw = sessionStorage.getItem(key);
    return raw === null ? fallback : (JSON.parse(raw) as T);
  } catch {
    return fallback;
  }
}

/** Đặt số lượng cho một sản phẩm: giữ nguyên vị trí dòng đã có, dòng mới thêm vào cuối. */
function upsert(lines: CartLine[], product: Product, quantity: number): CartLine[] {
  const i = lines.findIndex((l) => l.product.id === product.id);
  if (i < 0) return [...lines, { product, quantity }];
  return lines.map((l, j) => (j === i ? { product, quantity } : l));
}

/** Giỏ hàng lưu trong sessionStorage theo từng khách (không chứa thông tin đăng nhập). */
export function CartProvider({ customerId, children }: { customerId: number; children: ReactNode }) {
  const key = `pl-cart-${customerId}`;
  const [lines, setLines] = useState<CartLine[]>(() => stored<CartLine[]>(key, []));
  const [editing, setEditing] = useState<EditingOrder | null>(() => stored<EditingOrder | null>(`${key}-editing`, null));

  useEffect(() => {
    sessionStorage.setItem(key, JSON.stringify(lines));
  }, [key, lines]);
  useEffect(() => {
    if (editing) sessionStorage.setItem(`${key}-editing`, JSON.stringify(editing));
    else sessionStorage.removeItem(`${key}-editing`);
  }, [key, editing]);

  const set = useCallback((product: Product, quantity: number) => {
    // 0 là bỏ dòng.
    setLines((cur) => (quantity <= 0 ? cur.filter((l) => l.product.id !== product.id) : upsert(cur, product, quantity)));
  }, []);
  const setMany = useCallback((items: { product: Product; quantity: number }[]) => {
    setLines((cur) => items.reduce((next, { product, quantity }) => (quantity > 0 ? upsert(next, product, quantity) : next), cur));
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
