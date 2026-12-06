import { useMutation, useQueryClient } from '@tanstack/react-query';
import { NavLink, Outlet } from 'react-router';
import { api } from '../api';
import { useCart } from '../cart-context';
import { ME_KEY } from '../session';
import type { Me } from '../types';

export function Layout({ me }: { me: Me }) {
  const qc = useQueryClient();
  const cart = useCart();
  const logout = useMutation({
    mutationFn: () => api.post<void>('/auth/logout'),
    onSettled: () => {
      qc.clear();
      qc.setQueryData(ME_KEY, null);
    },
  });

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <strong>Phan Lâm</strong>
          <span className="customer">
            {me.customer.name}
            {me.customer.ref ? ` · ${me.customer.ref}` : ''}
          </span>
        </div>
        <button className="btn ghost small" onClick={() => logout.mutate()} disabled={logout.isPending}>
          Đăng xuất
        </button>
      </header>

      <nav className="tabs" aria-label="Chức năng">
        <NavLink to="/orders">Đơn hàng</NavLink>
        <NavLink to="/catalog">Đặt hàng</NavLink>
        <NavLink to="/cart">
          Giỏ{cart.count ? <span className="count">{cart.count}</span> : null}
        </NavLink>
        <NavLink to="/debt">Công nợ</NavLink>
      </nav>

      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
