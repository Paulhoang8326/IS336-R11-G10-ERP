import { createParamDecorator, ExecutionContext, UnauthorizedException } from '@nestjs/common';
import type { Request } from 'express';
import type { PortalSession } from './session';

/**
 * Commercial partner id của khách đang đăng nhập, lấy từ JWT. Mọi truy vấn dữ liệu khách phải ép domain
 * theo giá trị này; không bao giờ nhận partner id từ client.
 */
export const CurrentPartner = createParamDecorator((_: unknown, ctx: ExecutionContext): number => {
  const session = ctx.switchToHttp().getRequest<Request>().portalSession;
  if (!session) throw new UnauthorizedException();
  return session.partnerId;
});

export const CurrentSession = createParamDecorator((_: unknown, ctx: ExecutionContext): PortalSession => {
  const session = ctx.switchToHttp().getRequest<Request>().portalSession;
  if (!session) throw new UnauthorizedException();
  return session;
});
