import type { ReactNode } from 'react';

/* ---------- Icon nét 1.5px, 20px ---------- */
const paths: Record<string, ReactNode> = {
  orders: (
    <>
      <path d="M6 3.5h8l3 3V16.5H6z" />
      <path d="M9 9h5M9 12h5M9 6h2" />
    </>
  ),
  catalog: (
    <>
      <path d="M3.5 7.5h13l-1.2 9h-10.6z" />
      <path d="M7 7.5V6a3 3 0 0 1 6 0v1.5" />
    </>
  ),
  cart: (
    <>
      <path d="M2.5 3.5h2.2l1.9 9.5h8.6l1.6-6.5H5.6" />
      <circle cx="8" cy="16" r="1.2" />
      <circle cx="14" cy="16" r="1.2" />
    </>
  ),
  debt: (
    <>
      <rect x="3" y="5" width="14" height="10.5" rx="1.5" />
      <path d="M3 8.5h14M6 12.5h3" />
    </>
  ),
  logout: (
    <>
      <path d="M8 4H4.5v12H8" />
      <path d="M12 6.5 15.5 10 12 13.5M15.5 10H8" />
    </>
  ),
  download: (
    <>
      <path d="M10 3.5v9M6.5 9 10 12.5 13.5 9" />
      <path d="M4 15.5h12" />
    </>
  ),
  back: <path d="M12 4.5 6.5 10l5.5 5.5" />,
  search: (
    <>
      <circle cx="9" cy="9" r="5" />
      <path d="m13 13 3.5 3.5" />
    </>
  ),
  quick: <path d="M11 2.5 4.5 11h5l-1 6.5L15.5 9h-5z" />,
  user: (
    <>
      <circle cx="10" cy="7" r="3.2" />
      <path d="M3.8 16.5a6.4 6.4 0 0 1 12.4 0" />
    </>
  ),
  edit: (
    <>
      <path d="M12.5 4.5 15.5 7.5 7.5 15.5H4.5V12.5z" />
      <path d="M11 6l3 3" />
    </>
  ),
  trash: <path d="M3.5 5.5h13M8 9v5M12 9v5M5 5.5l.8 11h8.4l.8-11M7.5 5.5V3.5h5v2" />,
  close: <path d="M5 5l10 10M15 5 5 15" />,
  arrow: <path d="M4 10h12M11 5l5 5-5 5" />,
  chevron: <path d="m8 5 5 5-5 5" />,
  alert: (
    <>
      <circle cx="10" cy="10" r="7" />
      <path d="M10 6.5v4.5M10 13.5v.5" />
    </>
  ),
  repeat: (
    <>
      <path d="M4 9.5a6 6 0 0 1 10.5-4l1.5 1.5" />
      <path d="M16 3.5V7h-3.5" />
      <path d="M16 10.5a6 6 0 0 1-10.5 4L4 13" />
      <path d="M4 16.5V13h3.5" />
    </>
  ),
};

export function Icon({ name, size = 18 }: { name: keyof typeof paths | string; size?: number }) {
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 20 20" aria-hidden="true">
      {paths[name]}
    </svg>
  );
}
