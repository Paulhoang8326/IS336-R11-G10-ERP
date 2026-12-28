import { OrderFacts, orderStatus as statusOf, PickingFacts } from './order-status';

const trip = { vehicle: 'XE03 - Xe tải 2,5 tấn', stop: 2, stops: 3, date: '2026-12-07' };
const pk = (state: string, onTrip = false, picked = false): PickingFacts => ({ state, delivery: onTrip ? trip : null, picked });
const orderStatus = (o: Omit<OrderFacts, 'returned'> & { returned?: boolean }) => statusOf({ returned: false, ...o });

describe('orderStatus', () => {
  it('báo giá là Chờ duyệt, hủy là Đã hủy', () => {
    expect(orderStatus({ state: 'draft', pickings: [], shortDelivered: true }).label).toBe('Chờ duyệt');
    expect(orderStatus({ state: 'sent', pickings: [], shortDelivered: true }).code).toBe('pending');
    expect(orderStatus({ state: 'cancel', pickings: [pk('cancel')], shortDelivered: true }).code).toBe('cancelled');
  });

  it('đã xác nhận, chưa giữ hàng', () => {
    expect(orderStatus({ state: 'sale', pickings: [pk('confirmed')], shortDelivered: true }).label).toBe('Đã xác nhận');
  });

  it('phiếu Ready là Đang soạn hàng', () => {
    expect(orderStatus({ state: 'sale', pickings: [pk('assigned')], shortDelivered: true }).label).toBe('Đang soạn hàng');
  });

  it('đã xếp chuyến mà kho chưa soạn xong vẫn là Đang soạn hàng, kèm chuyến dự kiến', () => {
    const s = orderStatus({ state: 'sale', pickings: [pk('assigned', true)], shortDelivered: true });
    expect(s).toMatchObject({ code: 'preparing', label: 'Đang soạn hàng', delivery: trip });
    expect(orderStatus({ state: 'sale', pickings: [pk('confirmed', true)], shortDelivered: true }).code).toBe('preparing');
  });

  it('soạn xong mà chưa xếp chuyến vẫn là Đang soạn hàng', () => {
    expect(orderStatus({ state: 'sale', pickings: [pk('assigned', false, true)], shortDelivered: true }).label).toBe('Đang soạn hàng');
  });

  it('đã xếp chuyến và soạn xong là Đang giao, kèm xe và điểm X/Y', () => {
    const s = orderStatus({ state: 'sale', pickings: [pk('assigned', true, true)], shortDelivered: true });
    expect(s.code).toBe('delivering');
    expect(s.delivery).toEqual(trip);
  });

  it('giao đủ / giao thiếu không backorder', () => {
    expect(orderStatus({ state: 'sale', pickings: [pk('done', true)], shortDelivered: false }).label).toBe('Đã giao');
    expect(orderStatus({ state: 'sale', pickings: [pk('done', true)], shortDelivered: true }).label).toBe('Giao thiếu');
  });

  it('giao thiếu, backorder còn chờ hoặc đang giao', () => {
    const cho = orderStatus({ state: 'sale', pickings: [pk('done'), pk('assigned')], shortDelivered: true });
    expect(cho.code).toBe('partially_delivered');
    const soan = orderStatus({ state: 'sale', pickings: [pk('done'), pk('assigned', true)], shortDelivered: true });
    expect(soan.code).toBe('partially_delivered');
    const dang = orderStatus({ state: 'sale', pickings: [pk('done'), pk('assigned', true, true)], shortDelivered: true });
    expect(dang.code).toBe('delivering');
  });

  it('giao không thành công là Chờ giao lại; đi chuyến mới thì Đang giao', () => {
    const failed = { newDate: '2026-12-08T01:00:00.000Z' };
    const cho = orderStatus({ state: 'sale', pickings: [{ ...pk('assigned'), failed }], shortDelivered: true });
    expect(cho).toMatchObject({ code: 'preparing', label: 'Chờ giao lại', redeliveryDate: failed.newDate });
    const lai = orderStatus({ state: 'sale', pickings: [{ ...pk('assigned', true, true), failed }], shortDelivered: true });
    expect(lai.label).toBe('Đang giao');
    const chuaSoan = orderStatus({ state: 'sale', pickings: [{ ...pk('assigned', true), failed }], shortDelivered: true });
    expect(chuaSoan).toMatchObject({ label: 'Chờ giao lại', redeliveryDate: failed.newDate });
    const xong = orderStatus({ state: 'sale', pickings: [{ ...pk('done', true), failed }], shortDelivered: false });
    expect(xong.label).toBe('Đã giao');
    const motPhan = orderStatus({ state: 'sale', pickings: [pk('done'), { ...pk('assigned'), failed }], shortDelivered: true });
    expect(motPhan).toMatchObject({ code: 'partially_delivered', redeliveryDate: failed.newDate });
  });

  it('giao đủ rồi trả hàng là Đã giao, có trả hàng', () => {
    const s = orderStatus({ state: 'sale', pickings: [pk('done')], shortDelivered: false, returned: true });
    expect(s).toMatchObject({ code: 'delivered', label: 'Đã giao, có trả hàng' });
    const doi = orderStatus({ state: 'sale', pickings: [pk('done'), pk('assigned')], shortDelivered: false, returned: true });
    expect(doi.label).toBe('Đã giao, có trả hàng');
  });

  it('vừa giao thiếu vừa trả hàng vẫn là Giao thiếu, ghi chú có hàng trả', () => {
    const s = orderStatus({ state: 'sale', pickings: [pk('done')], shortDelivered: true, returned: true });
    expect(s.label).toBe('Giao thiếu');
    expect(s.note).toContain('trả lại');
    const con = orderStatus({ state: 'sale', pickings: [pk('done'), pk('assigned')], shortDelivered: true, returned: true });
    expect(con.label).toBe('Giao thiếu');
    expect(con.note).toContain('trả lại');
  });

  it('bỏ qua phiếu đã hủy', () => {
    expect(orderStatus({ state: 'sale', pickings: [pk('done'), pk('cancel')], shortDelivered: true }).label).toBe('Giao thiếu');
  });
});
