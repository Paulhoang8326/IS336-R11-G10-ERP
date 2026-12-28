/** Giá trị sale.order.origin của đơn khách tự đặt trên portal. */
export const PORTAL_ORIGIN = 'Portal';

export interface OrderDates {
  id: number;
  origin: string | false;
  date_order: string;
  create_date: string;
}

/**
 * Lúc đặt đơn (datetime UTC của Odoo). Odoo ghi đè date_order bằng giờ nhân viên bấm Confirm, nên đơn đặt trên portal
 * lấy create_date, là đúng lúc khách gửi đơn. Đơn nhân viên nhập và đơn nhập từ dữ liệu cũ giữ date_order: ở đó
 * create_date chỉ là lúc bản ghi được tạo.
 */
export function placedAt(o: Omit<OrderDates, 'id'>): string {
  return o.origin === PORTAL_ORIGIN ? o.create_date : o.date_order;
}

/** id các đơn của một trang, đơn đặt sau đứng trước (cùng giờ thì id lớn trước). */
export function pageByPlaced(orders: OrderDates[], offset: number, limit: number): number[] {
  return orders
    .map((o) => ({ id: o.id, at: placedAt(o) }))
    .sort((a, b) => (a.at === b.at ? b.id - a.id : a.at < b.at ? 1 : -1))
    .slice(offset, offset + limit)
    .map((o) => o.id);
}
