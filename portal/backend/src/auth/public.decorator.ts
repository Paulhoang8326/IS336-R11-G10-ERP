import { SetMetadata } from '@nestjs/common';

export const IS_PUBLIC = 'isPublic';
/** Bỏ qua AuthGuard (chỉ dùng cho đăng nhập). */
export const Public = () => SetMetadata(IS_PUBLIC, true);
