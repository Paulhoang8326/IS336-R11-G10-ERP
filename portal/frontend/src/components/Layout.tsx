import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { NavLink, Outlet } from 'react-router';
import { api } from '../api';
import { useCart } from '../cart-context';
import { ME_KEY } from '../session';
import type { DebtSummary, Me } from '../types';
import { Icon, Mark } from './ui';

/**
 * Khung: máy tính có sidebar 240px trên nền trang (không viền), nội dung chạy hết phần còn lại với lề 32px.
 * Dưới 960px sidebar gập thành thanh trên 52px (dấu, tên khách, nút Tài khoản) và thanh tab dưới 5 mục.
 */
export function Layout({ me }: { me: Me }) {
  const qc = useQueryClient();
  const cart = useCart();
  const debt = useQuery({ queryKey: ['debt-summary'], queryFn: () => api.get<DebtSummary>('/debt-summary') });
  const overdue = debt.data?.overdueCount ?? 0;
  const logout = useMutation({
    mutationFn: () => api.post<void>('/auth/logout'),
    onSettled: () => {
      qc.clear();
      qc.setQueryData(ME_KEY, null);
    },
  });

  const items = [
    { to: '/', icon: 'quick', label: 'Đặt nhanh', short: 'Đặt nhanh', count: 0, tone: '' },
    { to: '/catalog', icon: 'catalog', label: 'Sản phẩm', short: 'Sản phẩm', count: 0, tone: '' },
    { to: '/cart', icon: 'cart', label: 'Giỏ hàng', short: 'Giỏ', count: cart.count, tone: '' },
    { to: '/orders', icon: 'orders', label: 'Đơn hàng', short: 'Đơn', count: 0, tone: '' },
    { to: '/debt', icon: 'debt', label: 'Công nợ', short: 'Công nợ', count: overdue, tone: 'negative' },
  ];

  return (
    <div className="shell">
      <aside className="sidebar" aria-label="Điều hướng">
        <div className="brand">
          <Mark />
          <div>
            <strong>Phan Lâm</strong>
            <span>Cổng khách hàng</span>
          </div>
        </div>
        <div className="scope">
          <strong>{me.customer.name}</strong>
          <span>{[me.customer.ref, me.customer.address].filter(Boolean).join(' · ')}</span>
        </div>
        <nav className="nav">
          {items.map((i) => (
            <NavLink key={i.to} to={i.to} end={i.to === '/'}>
              <Icon name={i.icon} />
              <span>{i.label}</span>
              {i.count > 0 && (
                <span className={`count ${i.tone}`} aria-label={i.tone ? `${i.count} hóa đơn quá hạn` : `${i.count} mặt hàng`}>
                  {i.count}
                </span>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          {me.salesperson && (
            <p>
              <span className="muted">Nhân viên kinh doanh</span>
              <br />
              {me.salesperson}
            </p>
          )}
          <NavLink to="/account" className="account-link" title={me.login}>
            <Icon name="user" size={16} />
            <span className="ellipsis">{me.contactName || me.login}</span>
          </NavLink>
          <button type="button" className="btn text" onClick={() => logout.mutate()} disabled={logout.isPending}>
            <Icon name="logout" size={16} />
            Đăng xuất
          </button>
        </div>
      </aside>

      <header className="topbar">
        <Mark size={24} />
        <div className="topbar-scope">
          <strong className="ellipsis">{me.customer.name}</strong>
          <span>{me.customer.ref ?? 'Phan Lâm'}</span>
        </div>
        <NavLink to="/account" className="btn text icon-btn" aria-label="Tài khoản">
          <Icon name="user" size={20} />
        </NavLink>
      </header>

      <main className="canvas">
        <Outlet />
      </main>

      <nav className="tabbar" aria-label="Chức năng">
        {items.map((i) => (
          <NavLink key={i.to} to={i.to} end={i.to === '/'}>
            <span className="tab-icon">
              <Icon name={i.icon} size={22} />
              {i.count > 0 && <span className={`count ${i.tone}`}>{i.count}</span>}
            </span>
            <span>{i.short}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
