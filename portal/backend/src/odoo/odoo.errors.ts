import {
  ArgumentsHost,
  BadRequestException,
  Catch,
  ExceptionFilter,
  HttpException,
  Logger,
  ServiceUnavailableException,
} from '@nestjs/common';
import type { Response } from 'express';

/** Lỗi Odoo trả về qua JSON-RPC. Giữ tên lớp lỗi và thông điệp để ghi log; không bao giờ gửi debug ra client. */
export class OdooRpcError extends Error {
  constructor(
    readonly odooName: string,
    message: string,
    readonly debug?: string,
  ) {
    super(message);
    this.name = 'OdooRpcError';
  }

  /** UserError, ValidationError: thông điệp nghiệp vụ, đưa được cho khách. */
  get isBusinessError(): boolean {
    return /odoo\.exceptions\.(UserError|ValidationError)$/.test(this.odooName);
  }
}

/** Không kết nối được Odoo (mạng, timeout, Odoo đang khởi động). */
export class OdooUnavailableError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'OdooUnavailableError';
  }
}

@Catch(OdooRpcError, OdooUnavailableError)
export class OdooExceptionFilter implements ExceptionFilter {
  private readonly logger = new Logger('Odoo');

  catch(err: OdooRpcError | OdooUnavailableError, host: ArgumentsHost): void {
    const res = host.switchToHttp().getResponse<Response>();
    let http: HttpException;
    if (err instanceof OdooUnavailableError) {
      this.logger.error(err.message);
      http = new ServiceUnavailableException('Hệ thống ERP tạm thời không phản hồi, vui lòng thử lại sau');
    } else if (err.isBusinessError) {
      this.logger.warn(`${err.odooName}: ${err.message}`);
      http = new BadRequestException(err.message);
    } else {
      this.logger.error(`${err.odooName}: ${err.message}${err.debug ? `\n${err.debug}` : ''}`);
      http = new HttpException({ statusCode: 502, message: 'Lỗi xử lý từ hệ thống ERP' }, 502);
    }
    res.status(http.getStatus()).json(http.getResponse());
  }
}
