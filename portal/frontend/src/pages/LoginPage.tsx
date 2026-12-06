import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { useLocation, useNavigate } from 'react-router';
import { api } from '../api';
import { ErrorBlock, Mark } from '../components/ui';
import { ME_KEY } from '../session';
import type { Me } from '../types';

export function LoginPage() {
  const [login, setLogin] = useState('');
  const [password, setPassword] = useState('');
  const qc = useQueryClient();
  const nav = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from;

  const m = useMutation({
    mutationFn: () => api.post<Me>('/auth/login', { login, password }),
    onSuccess: (me) => {
      qc.setQueryData(ME_KEY, me);
      void nav(from && from !== '/login' ? from : '/orders', { replace: true });
    },
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    m.mutate();
  }

  return (
    <div className="login">
      <div className="login-col">
        <div className="brand">
          <Mark />
          <div>
            <strong>Phan Lâm</strong>
            <span>Nhà phân phối thực phẩm · Cần Thơ</span>
          </div>
        </div>
        <form className="panel login-form" onSubmit={submit}>
          <h1>Cổng khách hàng</h1>
          <p className="subline">Đặt hàng, xem xe giao tới đâu và công nợ của cửa hàng bạn.</p>
          <label className="field">
            <span>Email đăng nhập</span>
            <input
              type="text"
              inputMode="email"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              value={login}
              onChange={(e) => setLogin(e.target.value)}
              required
            />
          </label>
          <label className="field">
            <span>Mật khẩu</span>
            <input
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </label>
          {m.isError && <ErrorBlock error={m.error} />}
          <button className="btn primary block" type="submit" disabled={m.isPending}>
            {m.isPending ? 'Đang đăng nhập…' : 'Đăng nhập'}
          </button>
        </form>
        <p className="muted small login-help">
          Chưa có tài khoản hoặc quên mật khẩu? Gọi nhân viên kinh doanh phụ trách cửa hàng của bạn.
        </p>
      </div>
    </div>
  );
}
