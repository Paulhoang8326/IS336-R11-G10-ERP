import { BadRequestException, Injectable, UnauthorizedException } from '@nestjs/common';
import { JwtService } from '@nestjs/jwt';
import { Many2one, OdooClient, m2oId, m2oName } from '../odoo/odoo.client';
import { JwtPayload, PortalSession } from './session';
import { SessionCheck } from './session-check';

interface OdooUser {
  id: number;
  login: string;
  active: boolean;
  share: boolean;
  partner_id: Many2one;
}

interface OdooPartner {
  id: number;
  name: string;
  ref: string | false;
  commercial_partner_id: Many2one;
  street: string | false;
  street2: string | false;
  city: string | false;
  phone: string | false;
  user_id: Many2one;
}

export interface Me {
  login: string;
  contactName: string;
  customer: { id: number; name: string; ref: string | null; address: string; phone: string | null };
  salesperson: string | null;
}

const SAI = 'Sai tên đăng nhập hoặc mật khẩu';

@Injectable()
export class AuthService {
  constructor(
    private readonly odoo: OdooClient,
    private readonly jwt: JwtService,
    private readonly sessions: SessionCheck,
  ) {}

  /** Xác thực bằng chính user portal của khách (common.authenticate), chỉ nhận user portal (share). */
  async login(login: string, password: string): Promise<{ token: string; me: Me }> {
    const uid = await this.odoo.authenticate(login, password);
    if (!uid) throw new UnauthorizedException(SAI);
    const [user] = await this.odoo.read<OdooUser>('res.users', [uid], ['login', 'active', 'share', 'partner_id']);
    // User nội bộ (nhân viên) không dùng portal khách.
    if (!user?.active || !user.share || !user.partner_id) throw new UnauthorizedException(SAI);
    const [partner] = await this.odoo.read<OdooPartner>('res.partner', [user.partner_id[0]], ['commercial_partner_id']);
    const cp = partner && m2oId(partner.commercial_partner_id);
    if (!cp) throw new UnauthorizedException(SAI);
    const payload: JwtPayload = { sub: uid, cp, at: Date.now() };
    return { token: await this.jwt.signAsync(payload), me: await this.me({ uid, partnerId: cp }) };
  }

  /**
   * Đổi mật khẩu của user đang đăng nhập. Xong thì mọi phiên khác của user này bị từ chối, phiên hiện tại nhận
   * token mới.
   */
  async changePassword(session: PortalSession, current: string, next: string): Promise<string> {
    if (current === next) throw new BadRequestException('Mật khẩu mới phải khác mật khẩu hiện tại');
    const ok = await this.odoo.changePasswordAs(session.uid, current, next);
    if (!ok) throw new BadRequestException('Mật khẩu hiện tại không đúng');
    const now = Date.now();
    this.sessions.revokeEarlierSessions(session.uid, now);
    const payload: JwtPayload = { sub: session.uid, cp: session.partnerId, at: now };
    return this.jwt.signAsync(payload);
  }

  async me(session: PortalSession): Promise<Me> {
    const [user] = await this.odoo.read<OdooUser>('res.users', [session.uid], ['login', 'active', 'share', 'partner_id']);
    if (!user?.active || !user.share) throw new UnauthorizedException('Tài khoản đã bị khóa');
    const fields = ['name', 'ref', 'commercial_partner_id', 'street', 'street2', 'city', 'phone', 'user_id'];
    const ids = [...new Set([session.partnerId, m2oId(user.partner_id)].filter((x): x is number => !!x))];
    const partners = await this.odoo.read<OdooPartner>('res.partner', ids, fields);
    const kh = partners.find((p) => p.id === session.partnerId);
    const contact = partners.find((p) => p.id === m2oId(user.partner_id));
    // Partner của user phải vẫn thuộc khách trong JWT (đổi công ty thì phải đăng nhập lại).
    if (!kh || !contact || m2oId(contact.commercial_partner_id) !== session.partnerId) {
      throw new UnauthorizedException('Phiên đăng nhập không còn hợp lệ');
    }
    return {
      login: user.login,
      contactName: contact.name,
      customer: {
        id: kh.id,
        name: kh.name,
        ref: kh.ref || null,
        address: [kh.street, kh.street2, kh.city].filter(Boolean).join(', '),
        phone: kh.phone || null,
      },
      salesperson: m2oName(kh.user_id),
    };
  }
}
