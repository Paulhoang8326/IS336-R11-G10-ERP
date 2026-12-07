import type { CartLine } from './context';
import type { Product } from '../types';

/** Giá tạm tính theo bậc giá sỉ của khách; giá chính thức do Odoo tính khi NVKD duyệt. */
export function unitPrice(p: Product, qty: number): number {
  const tier = [...p.tiers].reverse().find((t) => qty >= t.minQuantity);
  return tier ? tier.price : p.listPrice;
}

export interface CartSums {
  /** Tạm tính theo bậc giá sỉ. */
  total: number;
  /** Cùng số lượng nhưng theo giá niêm yết. */
  list: number;
  /** Phần được giảm nhờ đủ mốc số lượng. */
  saved: number;
  /** Tổng số đơn vị của mọi dòng. */
  units: number;
}

export function cartSums(lines: CartLine[]): CartSums {
  let total = 0;
  let list = 0;
  let units = 0;
  for (const l of lines) {
    total += unitPrice(l.product, l.quantity) * l.quantity;
    list += l.product.listPrice * l.quantity;
    units += l.quantity;
  }
  return { total, list, saved: Math.max(0, list - total), units };
}
