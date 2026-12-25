import { plainToInstance } from 'class-transformer';
import { validateSync } from 'class-validator';
import { ChangePasswordDto, MIN_PASSWORD_LENGTH } from './change-password.dto';

const errors = (newPassword: string) =>
  validateSync(plainToInstance(ChangePasswordDto, { currentPassword: 'x', newPassword }));

describe('ChangePasswordDto', () => {
  it('tối thiểu 10 ký tự', () => expect(MIN_PASSWORD_LENGTH).toBe(10));
  it('9 ký tự bị từ chối', () => expect(errors('a'.repeat(9))).toHaveLength(1));
  it('10 ký tự được nhận', () => expect(errors('a'.repeat(10))).toHaveLength(0));
});
