import { createContext, useContext } from 'react';
import type { Product } from './types';

export interface CartLine {
  product: Product;
  quantity: number;
}

export interface Cart {
  lines: CartLine[];
  count: number;
  set: (product: Product, quantity: number) => void;
  remove: (productId: number) => void;
  clear: () => void;
}

export const CartContext = createContext<Cart | null>(null);

/** Giá tạm tính theo bậc giá sỉ của khách; giá chính thức do Odoo tính khi NVKD duyệt. */
export function unitPrice(p: Product, qty: number): number {
  const tier = [...p.tiers].reverse().find((t) => qty >= t.minQuantity);
  return tier ? tier.price : p.listPrice;
}

export function useCart(): Cart {
  const c = useContext(CartContext);
  if (!c) throw new Error('useCart ngoài CartProvider');
  return c;
}
