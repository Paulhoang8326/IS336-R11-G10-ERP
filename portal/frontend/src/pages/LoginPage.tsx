import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { useLocation, useNavigate } from 'react-router';
import { api } from '../api';
import { ErrorBox } from '../components/ui';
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
      <form className="card login-card" onSubmit={submit}>
        <h1>Cổng khách hàng</h1>
        <p className="muted">Nhà phân phối Phan Lâm</p>
        <label>
          Tên đăng nhập (email)
          <input
            type="text"
            inputMode="email"
            autoComplete="username"
            autoCapitalize="none"
            value={login}
            onChange={(e) => setLogin(e.target.value)}
            required
          />
        </label>
        <label>
          Mật khẩu
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>
        {m.isError && <ErrorBox error={m.error} />}
        <button className="btn primary block" type="submit" disabled={m.isPending}>
          {m.isPending ? 'Đang đăng nhập…' : 'Đăng nhập'}
        </button>
        <p className="muted small">Chưa có tài khoản? Liên hệ nhân viên kinh doanh của Phan Lâm.</p>
      </form>
    </div>
  );
}
