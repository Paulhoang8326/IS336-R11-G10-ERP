import { plainToInstance, Type } from 'class-transformer';
import {
  IsBoolean,
  IsIn,
  IsInt,
  IsNotEmpty,
  IsOptional,
  IsString,
  IsUrl,
  Matches,
  Max,
  Min,
  MinLength,
  validateSync,
} from 'class-validator';

/** Biến môi trường của portal API. Xem portal/backend/.env.example. */
export class Env {
  @Type(() => Number)
  @IsInt()
  @Min(1)
  @Max(65535)
  PORT = 3000;

  @IsUrl({ require_tld: false, require_protocol: true })
  ODOO_URL: string;

  @IsString()
  @IsNotEmpty()
  ODOO_DB: string;

  @IsString()
  @IsNotEmpty()
  ODOO_USER: string;

  @IsString()
  @IsNotEmpty()
  ODOO_PASSWORD: string;

  @Type(() => Number)
  @IsInt()
  @Min(1000)
  ODOO_TIMEOUT_MS = 30000;

  @IsString()
  @MinLength(32, { message: 'JWT_SECRET phải dài ít nhất 32 ký tự' })
  JWT_SECRET: string;

  @Type(() => Number)
  @IsInt()
  @Min(1)
  @Max(24 * 30)
  JWT_TTL_HOURS = 12;

  /** Bao lâu kiểm lại với Odoo một lần rằng user portal vẫn còn quyền (revoke, khóa, đổi công ty). */
  @Type(() => Number)
  @IsInt()
  @Min(5)
  @Max(3600)
  SESSION_RECHECK_SECONDS = 60;

  @Type(() => Boolean)
  @IsBoolean()
  COOKIE_SECURE = false;

  @Type(() => Number)
  @IsInt()
  @Min(1)
  LOGIN_RATE_LIMIT = 5;

  @Type(() => Number)
  @IsInt()
  @Min(1)
  LOGIN_RATE_TTL_SECONDS = 60;

  @Matches(/^([01]\d|2[0-3]):[0-5]\d$/, { message: 'ORDER_CUTOFF dạng HH:MM' })
  ORDER_CUTOFF = '17:00';

  @IsString()
  ORDER_TIMEZONE = 'Asia/Ho_Chi_Minh';

  @Type(() => Number)
  @IsInt()
  @Min(0)
  @Max(23)
  DELIVERY_HOUR = 8;

  @IsOptional()
  @IsString()
  DEFAULT_SALESPERSON_LOGIN?: string;

  /** Tồn có thể bán từ mức này trở xuống thì catalog báo "còn ít" kèm số lượng. */
  @Type(() => Number)
  @IsInt()
  @Min(0)
  STOCK_LOW_QTY = 20;

  /** Thư mục build của portal/frontend. Trống: không phục vụ giao diện (chạy dev bằng Vite). */
  @IsOptional()
  @IsString()
  WEB_DIST?: string;

  /** Số proxy tin cậy phía trước (Caddy) để lấy đúng IP khách cho giới hạn đăng nhập. */
  @Type(() => Number)
  @IsInt()
  @Min(0)
  TRUST_PROXY = 0;

  @IsIn(['development', 'production', 'test'])
  NODE_ENV = 'development';
}

export function validateEnv(raw: Record<string, unknown>): Env {
  const cleaned = Object.fromEntries(
    Object.entries(raw).map(([k, v]) => [k, v === '' ? undefined : v]),
  );
  // "false" -> false: Type(() => Boolean) coi mọi chuỗi khác rỗng là true.
  if (typeof cleaned.COOKIE_SECURE === 'string') {
    cleaned.COOKIE_SECURE = cleaned.COOKIE_SECURE.toLowerCase() === 'true';
  }
  const env = plainToInstance(Env, cleaned, { exposeDefaultValues: true });
  const errors = validateSync(env, { skipMissingProperties: false, whitelist: false });
  if (errors.length) {
    const detail = errors.flatMap((e) => Object.values(e.constraints ?? {})).join('; ');
    throw new Error(`Cấu hình portal API sai: ${detail}`);
  }
  try {
    new Intl.DateTimeFormat('en-US', { timeZone: env.ORDER_TIMEZONE });
  } catch {
    throw new Error(`ORDER_TIMEZONE không hợp lệ: ${env.ORDER_TIMEZONE}`);
  }
  return env;
}
