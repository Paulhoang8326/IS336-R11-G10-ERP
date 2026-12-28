import { OrderDates, pageByPlaced, placedAt } from './order-date';

const don = (id: number, origin: string | false, create_date: string, date_order: string): OrderDates => ({
  id,
  origin,
  create_date,
  date_order,
});

describe('giờ đặt hàng', () => {
  it('đơn portal: giờ khách gửi đơn, không phải giờ nhân viên xác nhận', () => {
    expect(placedAt(don(1, 'Portal', '2026-12-28 12:22:33', '2026-12-28 12:22:39'))).toBe('2026-12-28 12:22:33');
  });

  it('đơn khác giữ date_order, kể cả đơn nhập lùi ngày', () => {
    expect(placedAt(don(1, false, '2026-12-07 08:41:18', '2026-10-29 01:00:00'))).toBe('2026-10-29 01:00:00');
  });
});

describe('pageByPlaced', () => {
  const ds = [
    don(1, false, '2026-12-07 08:00:00', '2026-10-29 01:00:00'),
    don(2, 'Portal', '2026-12-10 01:00:00', '2026-12-12 09:00:00'), // xác nhận sau khi đơn 3 đã đặt
    don(3, 'Portal', '2026-12-11 01:00:00', '2026-12-11 01:00:00'),
    don(4, false, '2026-12-07 08:00:00', '2026-10-29 01:00:00'),
  ];

  it('đơn đặt sau đứng trước, cùng giờ thì id lớn trước', () => {
    expect(pageByPlaced(ds, 0, 20)).toEqual([3, 2, 4, 1]);
  });

  it('các trang nối nhau đủ đơn, không trùng', () => {
    expect([...pageByPlaced(ds, 0, 3), ...pageByPlaced(ds, 3, 3)]).toEqual([3, 2, 4, 1]);
    expect(pageByPlaced(ds, 6, 3)).toEqual([]);
  });
});
