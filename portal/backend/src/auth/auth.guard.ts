import { CanActivate, ExecutionContext, Injectable, UnauthorizedException } from '@nestjs/common';
import { Reflector } from '@nestjs/core';
import { JwtService } from '@nestjs/jwt';
import type { Request } from 'express';
import { IS_PUBLIC } from './public.decorator';
import { SessionCheck } from './session-check';
import { JwtPayload, SESSION_COOKIE } from './session';

/**
 * Guard toàn cục: mọi route dưới /api cần cookie JWT hợp lệ, trừ route gắn @Public(). Chữ ký đúng chưa đủ:
 * SessionCheck kiểm lại với Odoo để Revoke portal hay khóa user có hiệu lực trong vài chục giây.
 */
@Injectable()
export class AuthGuard implements CanActivate {
  constructor(
    private readonly reflector: Reflector,
    private readonly jwt: JwtService,
    private readonly sessions: SessionCheck,
  ) {}

  async canActivate(ctx: ExecutionContext): Promise<boolean> {
    if (this.reflector.getAllAndOverride<boolean>(IS_PUBLIC, [ctx.getHandler(), ctx.getClass()])) return true;
    const req = ctx.switchToHttp().getRequest<Request>();
    const token = (req.cookies as Record<string, string> | undefined)?.[SESSION_COOKIE];
    if (!token) throw new UnauthorizedException('Chưa đăng nhập');
    let payload: JwtPayload;
    try {
      payload = await this.jwt.verifyAsync<JwtPayload>(token);
    } catch {
      throw new UnauthorizedException('Phiên đăng nhập hết hạn, vui lòng đăng nhập lại');
    }
    if (!Number.isInteger(payload.sub) || !Number.isInteger(payload.cp)) throw new UnauthorizedException();
    await this.sessions.assertValid(payload.sub, payload.cp, payload.at ?? 0);
    req.portalSession = { uid: payload.sub, partnerId: payload.cp };
    return true;
  }
}
