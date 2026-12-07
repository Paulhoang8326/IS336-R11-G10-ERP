import { createContext, useContext } from 'react';
import type { Product } from '../types';
import { cartSums, type CartSums } from './pricing';

export interface CartLine {
  product: Product;
  quantity: number;
}

/** Đơn đang sửa: giỏ chứa hàng của đơn này, gửi giỏ là lưu thay đổi vào đơn thay vì tạo đơn mới. */
export interface EditingOrder {
  id: number;
  name: string;
}

export interface Cart {
  lines: CartLine[];
  editing: EditingOrder | null;
  count: number;
  set: (product: Product, quantity: number) => void;
  /** Bỏ nhiều mặt hàng một lần (đặt lại đơn, thêm hàng hay mua): số lượng mới thay số đang có. */
  setMany: (items: { product: Product; quantity: number }[]) => void;
  remove: (productId: number) => void;
  /** Bỏ hết hàng và thoát chế độ sửa đơn. */
  clear: () => void;
  /** Thay cả giỏ bằng hàng của một đơn đang chờ duyệt để sửa. */
  startEdit: (order: EditingOrder, items: { product: Product; quantity: number }[]) => void;
}

export const CartContext = createContext<Cart | null>(null);

export function useCart(): Cart {
  const c = useContext(CartContext);
  if (!c) throw new Error('useCart ngoài CartProvider');
  return c;
}

/** Giỏ cùng các tổng: tạm tính, theo giá niêm yết, phần được giảm, số đơn vị. */
export function useCartSums(): { cart: Cart } & CartSums {
  const cart = useCart();
  return { cart, ...cartSums(cart.lines) };
}

/** Mở ngăn kéo giỏ hàng (trượt từ phải, phần còn lại mờ đi). Layout giữ trạng thái mở. */
export const CartDrawerContext = createContext<() => void>(() => {});

export function useOpenCartDrawer(): () => void {
  return useContext(CartDrawerContext);
}
