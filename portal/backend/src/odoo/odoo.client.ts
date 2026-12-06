import { Injectable, Logger } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import type { Env } from '../config/env';
import { OdooRpcError, OdooUnavailableError } from './odoo.errors';

export type Domain = unknown[];
/** Many2one Odoo trả về: [id, tên] hoặc false. */
export type Many2one = [number, string] | false;

interface RpcErrorBody {
  message?: string;
  data?: { name?: string; message?: string; debug?: string };
}

export interface SearchOptions {
  limit?: number;
  offset?: number;
  order?: string;
  context?: Record<string, unknown>;
}

/**
 * Gọi Odoo qua JSON-RPC (/jsonrpc) bằng user kỹ thuật trong env. Mọi truy vấn dữ liệu khách đi qua đây;
 * service phải tự ép domain theo commercial partner của khách đang đăng nhập.
 */
@Injectable()
export class OdooClient {
  private readonly logger = new Logger(OdooClient.name);
  private readonly url: string;
  private readonly db: string;
  private readonly user: string;
  private readonly password: string;
  private readonly timeoutMs: number;
  private uid: Promise<number> | null = null;
  private sessionCookie: string | null = null;
  private seq = 0;

  constructor(config: ConfigService<Env, true>) {
    this.url = config.get('ODOO_URL', { infer: true }).replace(/\/+$/, '');
    this.db = config.get('ODOO_DB', { infer: true });
    this.user = config.get('ODOO_USER', { infer: true });
    this.password = config.get('ODOO_PASSWORD', { infer: true });
    this.timeoutMs = config.get('ODOO_TIMEOUT_MS', { infer: true });
  }

  private async post<T>(path: string, params: unknown, headers: Record<string, string> = {}) {
    let res: Response;
    try {
      res = await fetch(`${this.url}${path}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...headers },
        body: JSON.stringify({ jsonrpc: '2.0', method: 'call', id: ++this.seq, params }),
        signal: AbortSignal.timeout(this.timeoutMs),
      });
    } catch (e) {
      throw new OdooUnavailableError(`Không gọi được ${path}: ${(e as Error).message}`);
    }
    if (!res.ok) {
      throw new OdooUnavailableError(`${path} trả HTTP ${res.status}`);
    }
    const body = (await res.json()) as { result?: T; error?: RpcErrorBody };
    if (body.error) {
      const d = body.error.data ?? {};
      throw new OdooRpcError(d.name ?? 'odoo', (d.message ?? body.error.message ?? '').trim(), d.debug);
    }
    return { result: body.result as T, res };
  }

  private async call<T>(service: string, method: string, args: unknown[]): Promise<T> {
    return (await this.post<T>('/jsonrpc', { service, method, args })).result;
  }

  /** common.authenticate: uid nếu đúng login/mật khẩu, false nếu sai. Dùng cho đăng nhập của khách. */
  async authenticate(login: string, password: string): Promise<number | false> {
    return this.call<number | false>('common', 'authenticate', [this.db, login, password, {}]);
  }

  /**
   * Đổi mật khẩu bằng chính user portal: res.users.change_password chạy dưới quyền user đó, Odoo tự kiểm mật khẩu cũ.
   * Sai mật khẩu cũ: false (Odoo trả AccessDenied). User kỹ thuật không cần quyền gì thêm.
   */
  async changePasswordAs(uid: number, current: string, next: string): Promise<boolean> {
    try {
      await this.call('object', 'execute_kw', [this.db, uid, current, 'res.users', 'change_password', [current, next], {}]);
      return true;
    } catch (e) {
      if (e instanceof OdooRpcError && e.odooName.endsWith('AccessDenied')) return false;
      throw e;
    }
  }

  private techUid(): Promise<number> {
    if (!this.uid) {
      this.uid = this.authenticate(this.user, this.password).then((uid) => {
        if (!uid) throw new OdooUnavailableError(`User kỹ thuật ${this.user} không đăng nhập được Odoo`);
        return uid;
      });
      this.uid.catch(() => (this.uid = null));
    }
    return this.uid;
  }

  async executeKw<T>(model: string, method: string, args: unknown[] = [], kwargs: Record<string, unknown> = {}) {
    const uid = await this.techUid();
    try {
      return await this.call<T>('object', 'execute_kw', [this.db, uid, this.password, model, method, args, kwargs]);
    } catch (e) {
      // Mật khẩu kỹ thuật đổi khi đang chạy: đăng nhập lại lần sau.
      if (e instanceof OdooRpcError && e.odooName.endsWith('AccessDenied')) this.uid = null;
      throw e;
    }
  }

  searchRead<T>(model: string, domain: Domain, fields: string[], opts: SearchOptions = {}): Promise<T[]> {
    const { context, ...rest } = opts;
    return this.executeKw<T[]>(model, 'search_read', [domain], { fields, ...rest, ...(context ? { context } : {}) });
  }

  read<T>(model: string, ids: number[], fields: string[]): Promise<T[]> {
    if (!ids.length) return Promise.resolve([]);
    return this.executeKw<T[]>(model, 'read', [ids], { fields });
  }

  searchCount(model: string, domain: Domain): Promise<number> {
    return this.executeKw<number>(model, 'search_count', [domain]);
  }

  create(model: string, vals: Record<string, unknown>, context?: Record<string, unknown>): Promise<number> {
    return this.executeKw<number>(model, 'create', [vals], context ? { context } : {});
  }

  /** id của bản ghi theo XML id (module.name), hoặc null. */
  async xmlidToId(xmlid: string): Promise<number | null> {
    const [module, name] = xmlid.split('.');
    const r = await this.searchRead<{ res_id: number }>(
      'ir.model.data',
      [['module', '=', module], ['name', '=', name]],
      ['res_id'],
      { limit: 1 },
    );
    return r[0]?.res_id ?? null;
  }

  /**
   * PDF của report qweb (vd account.report_invoice) cho một bản ghi. Odoo không cho render report qua RPC
   * (phương thức private), nên đăng nhập web bằng user kỹ thuật rồi GET /report/pdf/... (giai đoạn 0, câu 3g).
   */
  async reportPdf(reportName: string, id: number): Promise<Buffer> {
    for (let lan = 0; lan < 2; lan++) {
      if (!this.sessionCookie) await this.loginWeb();
      let res: Response;
      try {
        res = await fetch(`${this.url}/report/pdf/${encodeURIComponent(reportName)}/${id}`, {
          headers: { Cookie: this.sessionCookie ?? '' },
          redirect: 'manual',
          signal: AbortSignal.timeout(this.timeoutMs * 2),
        });
      } catch (e) {
        throw new OdooUnavailableError(`Không tải được report: ${(e as Error).message}`);
      }
      const buf = Buffer.from(await res.arrayBuffer());
      if (res.status === 200 && buf.subarray(0, 5).toString() === '%PDF-') return buf;
      // Session hết hạn: Odoo chuyển về /web/login hoặc trả HTML. Đăng nhập lại một lần.
      this.logger.warn(`report ${reportName}/${id}: HTTP ${res.status}, đăng nhập web lại`);
      this.sessionCookie = null;
    }
    throw new OdooUnavailableError(`Odoo không trả PDF cho ${reportName}/${id}`);
  }

  private async loginWeb(): Promise<void> {
    const { result, res } = await this.post<{ uid?: number }>('/web/session/authenticate', {
      db: this.db,
      login: this.user,
      password: this.password,
    });
    const cookie = res.headers
      .getSetCookie()
      .map((c) => c.split(';')[0])
      .find((c) => c.startsWith('session_id='));
    if (!result?.uid || !cookie) throw new OdooUnavailableError('Không mở được phiên web Odoo cho user kỹ thuật');
    this.sessionCookie = cookie;
  }
}

/** "YYYY-MM-DD HH:MM:SS" (UTC, như Odoo lưu) -> ISO 8601; false -> null. */
export function odooDatetime(v: string | false | null | undefined): string | null {
  return v ? `${v.replace(' ', 'T')}Z` : null;
}

export function odooDate(v: string | false | null | undefined): string | null {
  return v || null;
}

export function m2oId(v: Many2one): number | null {
  return v ? v[0] : null;
}

export function m2oName(v: Many2one): string | null {
  return v ? v[1] : null;
}
