import { isEditable } from './orders.service';

describe('isEditable', () => {
  it('báo giá nháp đặt từ portal: sửa/hủy được', () => expect(isEditable({ state: 'draft', origin: 'Portal' })).toBe(true));
  it.each([
    ['báo giá NVKD tự tạo', { state: 'draft', origin: false as const }],
    ['NVKD đã gửi báo giá', { state: 'sent', origin: 'Portal' }],
    ['đã xác nhận', { state: 'sale', origin: 'Portal' }],
    ['đã hủy', { state: 'cancel', origin: 'Portal' }],
  ])('%s: không', (_, o) => expect(isEditable(o)).toBe(false));
});
