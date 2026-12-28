import { ReturnMove, splitDelivered } from './returns';

const tra = (quantity: number, toRefund = true): ReturnMove => ({ quantity, from: 'customer', to: 'internal', toRefund });
const giaoLai = (quantity: number, toRefund = true): ReturnMove => ({ quantity, from: 'internal', to: 'customer', toRefund });

describe('splitDelivered', () => {
  it('không có phiếu trả thì giữ qty_delivered', () => {
    expect(splitDelivered(3, [])).toEqual({ delivered: 3, returned: 0 });
  });

  it('giao đủ 4 rồi trả 1 hoặc trả hết: vẫn là đã giao 4', () => {
    expect(splitDelivered(3, [tra(1)])).toEqual({ delivered: 4, returned: 1 });
    expect(splitDelivered(0, [tra(1), tra(3)])).toEqual({ delivered: 4, returned: 4 });
  });

  it('trả rồi giao lại thì bù vào số trả, không tính là giao thêm', () => {
    expect(splitDelivered(4, [tra(1), giaoLai(1)])).toEqual({ delivered: 4, returned: 0 });
  });

  it('phiếu trả không cập nhật đơn (bỏ tích Update quantities): Odoo không trừ qty_delivered', () => {
    expect(splitDelivered(4, [tra(1, false)])).toEqual({ delivered: 4, returned: 1 });
  });

  it('bỏ qua chặng nội bộ và làm tròn số lẻ do đổi đơn vị', () => {
    expect(splitDelivered(4, [{ quantity: 1, from: 'internal', to: 'internal', toRefund: true }])).toEqual({ delivered: 4, returned: 0 });
    expect(splitDelivered(2 / 3, [tra(1 / 3)])).toEqual({ delivered: 1, returned: 0.333 });
  });
});
