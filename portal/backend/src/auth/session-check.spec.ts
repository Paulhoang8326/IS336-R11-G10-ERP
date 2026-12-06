import { UnauthorizedException } from '@nestjs/common';
import type { ConfigService } from '@nestjs/config';
import type { Env } from '../config/env';
import type { OdooClient } from '../odoo/odoo.client';
import { SessionCheck } from './session-check';

function setup(user: { active: boolean; share: boolean; commercial_partner_id: [number, string] | false } | undefined) {
  const read = jest.fn().mockResolvedValue(user ? [user] : []);
  const odoo = { read } as unknown as OdooClient;
  const config = { get: () => 60 } as unknown as ConfigService<Env, true>;
  return { check: new SessionCheck(odoo, config), read };
}

describe('SessionCheck', () => {
  const ok = { active: true, share: true, commercial_partner_id: [10, 'KH'] as [number, string] };

  it('nhận phiên hợp lệ và nhớ kết quả, không gọi Odoo lần hai', async () => {
    const { check, read } = setup(ok);
    await check.assertValid(7, 10, 0);
    await check.assertValid(7, 10, 0);
    expect(read).toHaveBeenCalledTimes(1);
  });

  it.each([
    ['user bị lưu trữ (Revoke portal)', { ...ok, active: false }],
    ['user nội bộ', { ...ok, share: false }],
    ['contact chuyển sang công ty khác', { ...ok, commercial_partner_id: [11, 'KH khác'] as [number, string] }],
    ['user không còn', undefined],
  ])('từ chối khi %s', async (_, user) => {
    const { check } = setup(user);
    await expect(check.assertValid(7, 10, 0)).rejects.toBeInstanceOf(UnauthorizedException);
  });

  it('từ chối phiên cấp trước lần đổi mật khẩu, nhận phiên mới', async () => {
    const { check } = setup(ok);
    check.revokeEarlierSessions(7, 1000);
    await expect(check.assertValid(7, 10, 999)).rejects.toBeInstanceOf(UnauthorizedException);
    await expect(check.assertValid(7, 10, 1000)).resolves.toBeUndefined();
  });
});
