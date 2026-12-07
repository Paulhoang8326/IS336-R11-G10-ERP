import { useQuery } from '@tanstack/react-query';
import { useCallback, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router';
import { api } from '../lib/api';
import { CartDrawerContext, useCart } from '../cart/context';
import { cutoffProgress, useDeliveryWindow } from '../orders/delivery-window';
import { fmtDuration, fmtWeekday } from '../lib/format';
import type { DebtSummary, Me } from '../types';
import { CartDrawer } from '../cart/CartDrawer';
import { Icon, Mark } from './ui';

/**
 * Khung: thanh menu ngang (logo, 4 mục, nút giỏ, tài khoản), dải giờ chốt trên các trang chọn hàng, nội dung tối đa
 * 1200px. Dưới 860px menu ngang ẩn, thay bằng thanh tab 4 mục ở đáy màn.
 */
export function Layout({ me }: { me: Me }) {
  const cart = useCart();
  const loc = useLocation();
  const [drawer, setDrawer] = useState(false);
  const openDrawer = useCallback(() => setDrawer(true), []);
  const closeDrawer = useCallback(() => setDrawer(false), []);
  const debt = useQuery({ queryKey: ['debt-summary'], queryFn: () => api.get<DebtSummary>('/debt-summary') });
  const overdue = debt.data?.overdueCount ?? 0;
  const shopping = loc.pathname === '/' || loc.pathname === '/catalog';

  const items = [
    { to: '/', icon: 'quick', label: 'Đặt nhanh', count: 0 },
    { to: '/catalog', icon: 'catalog', label: 'Sản phẩm', count: 0 },
    { to: '/orders', icon: 'orders', label: 'Đơn hàng', count: 0 },
    { to: '/debt', icon: 'debt', label: 'Công nợ', count: overdue },
  ];

  return (
    <CartDrawerContext.Provider value={openDrawer}>
      <header className="topbar">
        <div className="topbar-in">
          <Link to="/" className="brand" aria-label="Phan Lâm, về trang Đặt nhanh">
            <Mark />
            <strong>Phan Lâm</strong>
          </Link>
          <nav className="nav" aria-label="Chức năng">
            {items.map((i) => (
              <NavLink key={i.to} to={i.to} end={i.to === '/'}>
                {i.label}
                {i.count > 0 && (
                  <span className="count" aria-label={`${i.count} hóa đơn quá hạn`}>
                    {i.count}
                  </span>
                )}
              </NavLink>
            ))}
          </nav>
          <div className="top-actions">
            {loc.pathname === '/cart' ? (
              <span className="cart-btn active" aria-current="page">
                <Icon name="cart" size={20} />
                <span className="label">Giỏ hàng</span>
                {cart.count > 0 && <span className="count">{cart.count}</span>}
              </span>
            ) : (
              <button type="button" className="cart-btn" onClick={openDrawer}>
                <Icon name="cart" size={20} />
                <span className="label">Giỏ hàng</span>
                {cart.count > 0 && <span className="count" aria-label={`${cart.count} mặt hàng`}>{cart.count}</span>}
              </button>
            )}
            <NavLink to="/account" className="account-link" title={me.login} aria-label="Tài khoản">
              <span className="who">
                <strong>{me.customer.name}</strong>
                <span>{me.customer.ref ?? me.contactName}</span>
              </span>
              <span className="avatar">
                <Icon name="user" size={20} />
              </span>
            </NavLink>
          </div>
        </div>
      </header>

      {shopping && <CutoffBand />}

      <main className="canvas">
        <Outlet />
      </main>

      <nav className="tabbar" aria-label="Chức năng">
        {items.map((i) => (
          <NavLink key={i.to} to={i.to} end={i.to === '/'}>
            <Icon name={i.icon} size={22} />
            <span>{i.label}</span>
            {i.count > 0 && <span className="count">{i.count}</span>}
          </NavLink>
        ))}
      </nav>

      {drawer && <CartDrawer onClose={closeDrawer} />}
    </CartDrawerContext.Provider>
  );
}

/** Dải giờ chốt dưới thanh menu: còn bao lâu tới giờ chốt và đơn đặt bây giờ giao ngày nào. */
function CutoffBand() {
  const { window: w, now } = useDeliveryWindow();
  if (!w) return <div className="band" aria-hidden="true"><div className="band-in" /></div>;
  const left = new Date(w.cutoffAt).getTime() - now;
  return (
    <div className={w.beforeCutoff ? 'band' : 'band past'} role="status">
      <div className="band-in">
        <strong>
          {w.beforeCutoff ? `Chốt đơn ${w.cutoff} hôm nay, còn ${fmtDuration(left)}` : `Đã qua giờ chốt ${w.cutoff}`}
        </strong>
        <span>
          {w.beforeCutoff
            ? `Gửi trước giờ chốt, giao ${fmtWeekday(w.deliveryDate)}`
            : `Đơn đặt bây giờ giao ${fmtWeekday(w.deliveryDate)}. Chốt tiếp theo còn ${fmtDuration(left)}`}
        </span>
        <span className="band-bar" aria-hidden="true">
          <i style={{ width: `${Math.round(cutoffProgress(w, now) * 100)}%` }} />
        </span>
      </div>
    </div>
  );
}
