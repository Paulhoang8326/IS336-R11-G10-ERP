import { commitmentDate, deliveryWindow } from './delivery-date';

const TZ = 'Asia/Ho_Chi_Minh';
// Giờ Việt Nam = UTC+7.
const vn = (s: string) => new Date(`${s}+07:00`);

describe('commitmentDate', () => {
  it('đặt trước giờ chốt: giao ngày mai lúc 08:00 giờ VN', () => {
    const r = commitmentDate(vn('2026-12-06T16:59:00'), '17:00', TZ, 8);
    expect(r.beforeCutoff).toBe(true);
    expect(r.date).toBe('2026-12-07');
    expect(r.utc.toISOString()).toBe('2026-12-07T01:00:00.000Z');
  });

  it('đúng giờ chốt trở đi: giao ngày kia', () => {
    expect(commitmentDate(vn('2026-12-06T17:00:00'), '17:00', TZ, 8).date).toBe('2026-12-08');
    expect(commitmentDate(vn('2026-12-06T23:30:00'), '17:00', TZ, 8).date).toBe('2026-12-08');
  });

  it('dùng ngày theo giờ VN, không theo UTC', () => {
    // 2026-12-06 18:00 UTC = 01:00 ngày 07/12 giờ VN, trước giờ chốt -> giao 08/12.
    const r = commitmentDate(new Date('2026-12-06T18:00:00Z'), '17:00', TZ, 8);
    expect(r.date).toBe('2026-12-08');
  });

  it('qua tháng, qua năm', () => {
    expect(commitmentDate(vn('2026-12-31T10:00:00'), '17:00', TZ, 8).date).toBe('2027-01-01');
    expect(commitmentDate(vn('2026-02-27T18:00:00'), '17:00', TZ, 8).date).toBe('2026-03-01');
  });
});

describe('deliveryWindow', () => {
  it('trước giờ chốt: chốt 17:00 hôm nay, giao ngày mai', () => {
    const w = deliveryWindow(vn('2026-12-06T14:47:00'), '17:00', TZ, 8);
    expect(w).toMatchObject({ beforeCutoff: true, deliveryDate: '2026-12-07', cutoffAt: '2026-12-06T10:00:00.000Z' });
  });

  it('sau giờ chốt: chốt 17:00 ngày mai, giao ngày kia', () => {
    const w = deliveryWindow(vn('2026-12-06T17:00:00'), '17:00', TZ, 8);
    expect(w).toMatchObject({ beforeCutoff: false, deliveryDate: '2026-12-08', cutoffAt: '2026-12-07T10:00:00.000Z' });
  });

  it('giờ chốt có phút', () => {
    expect(deliveryWindow(vn('2026-12-06T09:00:00'), '16:30', TZ, 8).cutoffAt).toBe('2026-12-06T09:30:00.000Z');
  });
});
