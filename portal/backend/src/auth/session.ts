/** Nội dung JWT: chỉ uid của user portal và commercial partner của khách. */
export interface PortalSession {
  uid: number;
  partnerId: number;
}

export interface JwtPayload {
  sub: number;
  cp: number;
  /** Thời điểm cấp, mili giây (iat của JWT chỉ tới giây, không đủ để phân biệt phiên cấp ngay trước khi đổi mật khẩu). */
  at?: number;
}

export const SESSION_COOKIE = 'pl_portal';

declare module 'express' {
  interface Request {
    portalSession?: PortalSession;
  }
}
