import { IsString, MaxLength, MinLength } from 'class-validator';

/** Cùng mức với MK_TOI_THIEU trong scripts/setup_security.py và MIN trong frontend AccountPage.tsx. */
export const MIN_PASSWORD_LENGTH = 10;

export class ChangePasswordDto {
  @IsString()
  @MinLength(1)
  @MaxLength(128)
  currentPassword: string;

  /** Kiểm ở đây để báo lỗi rõ, và để vẫn chặn khi Odoo chưa bật auth_password_policy. */
  @IsString()
  @MinLength(MIN_PASSWORD_LENGTH, { message: `Mật khẩu mới cần ít nhất ${MIN_PASSWORD_LENGTH} ký tự` })
  @MaxLength(128)
  newPassword: string;
}
