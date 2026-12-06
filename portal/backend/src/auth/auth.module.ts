import { Module } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { APP_GUARD } from '@nestjs/core';
import { JwtModule } from '@nestjs/jwt';
import { ThrottlerModule } from '@nestjs/throttler';
import type { Env } from '../config/env';
import { AuthController } from './auth.controller';
import { AuthGuard } from './auth.guard';
import { AuthService } from './auth.service';
import { SessionCheck } from './session-check';

@Module({
  imports: [
    JwtModule.registerAsync({
      inject: [ConfigService],
      useFactory: (config: ConfigService<Env, true>) => ({
        secret: config.get('JWT_SECRET', { infer: true }),
        signOptions: { expiresIn: `${config.get('JWT_TTL_HOURS', { infer: true })}h`, algorithm: 'HS256' },
        verifyOptions: { algorithms: ['HS256'] },
      }),
    }),
    // Chỉ áp cho route gắn @UseGuards(ThrottlerGuard): đăng nhập và đổi mật khẩu.
    ThrottlerModule.forRootAsync({
      inject: [ConfigService],
      useFactory: (config: ConfigService<Env, true>) => ({
        throttlers: [
          {
            name: 'login',
            ttl: config.get('LOGIN_RATE_TTL_SECONDS', { infer: true }) * 1000,
            limit: config.get('LOGIN_RATE_LIMIT', { infer: true }),
          },
        ],
        errorMessage: 'Thử quá nhiều lần, vui lòng đợi ít phút rồi thử lại',
      }),
    }),
  ],
  controllers: [AuthController],
  providers: [AuthService, SessionCheck, { provide: APP_GUARD, useClass: AuthGuard }],
})
export class AuthModule {}
