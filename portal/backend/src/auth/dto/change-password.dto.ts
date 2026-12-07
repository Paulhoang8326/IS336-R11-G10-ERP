import { IsString, MaxLength, MinLength } from 'class-validator';

export class ChangePasswordDto {
  @IsString()
  @MinLength(1)
  @MaxLength(128)
  currentPassword: string;

  /** Odoo không bật chính sách độ dài mật khẩu, nên portal tự đặt tối thiểu 8 ký tự. */
  @IsString()
  @MinLength(8, { message: 'Mật khẩu mới cần ít nhất 8 ký tự' })
  @MaxLength(128)
  newPassword: string;
}
