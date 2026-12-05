import { existsSync } from 'node:fs';
import { DynamicModule, Module } from '@nestjs/common';
import { ConfigModule } from '@nestjs/config';
import { ServeStaticModule } from '@nestjs/serve-static';
import { AuthModule } from './auth/auth.module';
import { validateEnv } from './config/env';
import { OdooModule } from './odoo/odoo.module';

/** Giao diện portal/web đã build (production: một container). Dev chạy Vite riêng nên bỏ qua. */
function webModule(): DynamicModule[] {
  const dist = process.env.WEB_DIST;
  if (!dist || !existsSync(dist)) return [];
  return [ServeStaticModule.forRoot({ rootPath: dist, exclude: ['/api/{*path}'] })];
}

@Module({
  imports: [
    ConfigModule.forRoot({ isGlobal: true, cache: true, validate: validateEnv }),
    OdooModule,
    AuthModule,
    ...webModule(),
  ],
})
export class AppModule {}
