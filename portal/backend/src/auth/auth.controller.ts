import { Body, Controller, Get, HttpCode, Post, Res, UseGuards } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { ThrottlerGuard } from '@nestjs/throttler';
import type { CookieOptions, Response } from 'express';
import type { Env } from '../config/env';
import { AuthService, Me } from './auth.service';
import { CurrentSession } from './current-partner.decorator';
import { ChangePasswordDto } from './dto/change-password.dto';
import { LoginDto } from './dto/login.dto';
import { Public } from './public.decorator';
import { PortalSession, SESSION_COOKIE } from './session';

@Controller('auth')
export class AuthController {
  private readonly cookie: CookieOptions;

  constructor(
    private readonly auth: AuthService,
    config: ConfigService<Env, true>,
  ) {
    this.cookie = {
      httpOnly: true,
      sameSite: 'lax',
      secure: config.get('COOKIE_SECURE', { infer: true }),
      path: '/api',
      maxAge: config.get('JWT_TTL_HOURS', { infer: true }) * 3600 * 1000,
    };
  }

  @Public()
  @UseGuards(ThrottlerGuard)
  @Post('login')
  @HttpCode(200)
  async login(@Body() dto: LoginDto, @Res({ passthrough: true }) res: Response): Promise<Me> {
    const { token, me } = await this.auth.login(dto.login.trim(), dto.password);
    res.cookie(SESSION_COOKIE, token, this.cookie);
    return me;
  }

  @Public()
  @Post('logout')
  @HttpCode(204)
  logout(@Res({ passthrough: true }) res: Response): void {
    const { maxAge: _maxAge, ...opts } = this.cookie;
    res.clearCookie(SESSION_COOKIE, opts);
  }

  /** Cùng giới hạn số lần như đăng nhập, vì endpoint này cũng thử được mật khẩu. */
  @UseGuards(ThrottlerGuard)
  @Post('password')
  @HttpCode(204)
  async changePassword(
    @CurrentSession() session: PortalSession,
    @Body() dto: ChangePasswordDto,
    @Res({ passthrough: true }) res: Response,
  ): Promise<void> {
    const token = await this.auth.changePassword(session, dto.currentPassword, dto.newPassword);
    res.cookie(SESSION_COOKIE, token, this.cookie);
  }

  @Get('me')
  me(@CurrentSession() session: PortalSession): Promise<Me> {
    return this.auth.me(session);
  }
}
