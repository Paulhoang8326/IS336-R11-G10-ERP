import { stockOf } from './catalog.service';

describe('stockOf', () => {
  it('không quản lý tồn: null', () => expect(stockOf({ free_qty: 0, is_storable: false }, 20)).toBeNull());
  it('hết hàng, kể cả tồn âm', () => expect(stockOf({ free_qty: -3, is_storable: true }, 20)).toEqual({ status: 'out', quantity: 0 }));
  it('còn ít: trả số lượng', () => expect(stockOf({ free_qty: 7, is_storable: true }, 20)).toEqual({ status: 'low', quantity: 7 }));
  it('còn nhiều: không lộ số lượng', () => expect(stockOf({ free_qty: 1140, is_storable: true }, 20)).toEqual({ status: 'in', quantity: null }));
});
