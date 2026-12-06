/** Nội dung JWT: chỉ uid của user portal và commercial partner của khách. */
export interface PortalSession {
  uid: number;
  partnerId: number;
}

export interface JwtPayload {
  sub: number;
  cp: number;
}

export const SESSION_COOKIE = 'pl_portal';

declare module 'express' {
  interface Request {
    portalSession?: PortalSession;
  }
}
