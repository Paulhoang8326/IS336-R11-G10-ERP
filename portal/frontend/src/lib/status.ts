import type { OrderStatusCode } from '../types';

/** Các bước của một đơn trên portal, theo thứ tự. "Giao thiếu" dừng ở bước cuối. */
export const STEPS = ['Chờ duyệt', 'Đã xác nhận', 'Đang soạn hàng', 'Đang giao', 'Đã giao'] as const;

const STEP_OF: Record<OrderStatusCode, number> = {
  pending: 0,
  confirmed: 1,
  preparing: 2,
  delivering: 3,
  delivered: 4,
  partially_delivered: 4,
  cancelled: -1,
};

/** Chỉ số bước (0–4) của trạng thái; -1 khi đơn bị hủy. */
export function stepOf(code: OrderStatusCode): number {
  return STEP_OF[code];
}

/** Đơn còn đang xử lý (chưa giao xong, chưa hủy). */
export const isOpen = (code: OrderStatusCode) => code !== 'delivered' && code !== 'partially_delivered' && code !== 'cancelled';
