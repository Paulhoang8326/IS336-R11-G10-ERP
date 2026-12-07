import { Injectable, UnauthorizedException } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import type { Env } from '../config/env';
import { Many2one, OdooClient, m2oId } from '../odoo/odoo.client';

interface UserState {
  active: boolean;
  share: boolean;
  commercial_partner_id: Many2one;
}

/**
 * Kiểm lại với Odoo rằng phiên vẫn còn hiệu lực: user còn active, vẫn là user portal (share) và vẫn thuộc đúng
 * khách trong JWT. Revoke portal, lưu trữ user hay chuyển contact sang công ty khác trong Odoo thì phiên bị từ chối
 * chậm nhất sau SESSION_RECHECK_SECONDS. Kết quả hợp lệ được nhớ ngắn để không gọi Odoo ở mọi request.
 *
 * Đổi mật khẩu qua portal thì mọi phiên cấp trước thời điểm đó bị từ chối (nhớ trong bộ nhớ tiến trình:
 * khởi động lại backend thì mất, khi đó phiên cũ còn dùng được tới khi hết hạn).
 */
@Injectable()
export class SessionCheck {
  private readonly ttlMs: number;
  private readonly ok = new Map<number, { partnerId: number; until: number }>();
  private readonly pending = new Map<number, Promise<UserState | undefined>>();
  private readonly revokedBefore = new Map<number, number>();

  constructor(
    private readonly odoo: OdooClient,
    config: ConfigService<Env, true>,
  ) {
    this.ttlMs = config.get('SESSION_RECHECK_SECONDS', { infer: true }) * 1000;
  }

  /** Ném UnauthorizedException nếu phiên (uid, khách, thời điểm cấp) không còn hợp lệ. */
  async assertValid(uid: number, partnerId: number, issuedAt: number): Promise<void> {
    const cut = this.revokedBefore.get(uid);
    if (cut !== undefined && issuedAt < cut) throw new UnauthorizedException('Mật khẩu đã đổi, vui lòng đăng nhập lại');
    const hit = this.ok.get(uid);
    const now = Date.now();
    if (hit && hit.until > now && hit.partnerId === partnerId) return;

    let p = this.pending.get(uid);
    if (!p) {
      p = this.odoo
        .read<UserState>('res.users', [uid], ['active', 'share', 'commercial_partner_id'])
        .then((r) => r[0])
        .finally(() => this.pending.delete(uid));
      this.pending.set(uid, p);
    }
    const u = await p;
    if (!u?.active || !u.share || m2oId(u.commercial_partner_id) !== partnerId) {
      this.ok.delete(uid);
      throw new UnauthorizedException('Tài khoản không còn quyền truy cập cổng khách hàng');
    }
    this.ok.set(uid, { partnerId, until: now + this.ttlMs });
  }

  /** Mọi phiên của uid cấp trước thời điểm này (mili giây, claim at của JWT) không còn dùng được. */
  revokeEarlierSessions(uid: number, nowMs: number): void {
    this.revokedBefore.set(uid, nowMs);
    this.ok.delete(uid);
  }
}
