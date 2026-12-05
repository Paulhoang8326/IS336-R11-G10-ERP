import { Global, Module } from '@nestjs/common';
import { APP_FILTER } from '@nestjs/core';
import { OdooClient } from './odoo.client';
import { OdooExceptionFilter } from './odoo.errors';

@Global()
@Module({
  providers: [OdooClient, { provide: APP_FILTER, useClass: OdooExceptionFilter }],
  exports: [OdooClient],
})
export class OdooModule {}
