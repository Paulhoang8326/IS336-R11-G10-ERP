import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { api } from '../api';
import { ErrorBlock, Icon } from '../components/ui';
import { ME_KEY } from '../session';
import type { Me } from '../types';

const MIN = 8;

export function AccountPage({ me }: { me: Me }) {
  const qc = useQueryClient();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [again, setAgain] = useState('');
  const [local, setLocal] = useState<string | null>(null);

  const change = useMutation({
    mutationFn: () => api.post<void>('/auth/password', { currentPassword: current, newPassword: next }),
    onSuccess: () => {
      setCurrent('');
      setNext('');
      setAgain('');
    },
  });
  const logout = useMutation({
    mutationFn: () => api.post<void>('/auth/logout'),
    onSettled: () => {
      qc.clear();
      qc.setQueryData(ME_KEY, null);
    },
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    change.reset();
    if (next.length < MIN) return setLocal(`Mật khẩu mới cần ít nhất ${MIN} ký tự.`);
    if (next !== again) return setLocal('Hai lần nhập mật khẩu mới không giống nhau.');
    if (next === current) return setLocal('Mật khẩu mới phải khác mật khẩu hiện tại.');
    setLocal(null);
    change.mutate();
  }

  return (
    <div className="page narrow">
      <header className="title-row">
        <div>
          <h1>Tài khoản</h1>
          <p className="subline">
            {me.contactName && me.contactName !== me.customer.name ? `${me.contactName} · ${me.customer.name}` : me.customer.name}
          </p>
        </div>
      </header>

      <section className="panel" aria-labelledby="acc-h">
        <div className="panel-head">
          <h2 id="acc-h">Thông tin</h2>
        </div>
        <dl className="kv kv-form">
          <div>
            <dt>Đăng nhập</dt>
            <dd className="ellipsis">{me.login}</dd>
          </div>
          <div>
            <dt>Khách hàng</dt>
            <dd>
              {me.customer.name}
              {me.customer.ref ? <span className="muted code"> · {me.customer.ref}</span> : null}
            </dd>
          </div>
          {me.customer.address && (
            <div>
              <dt>Địa chỉ giao</dt>
              <dd>{me.customer.address}</dd>
            </div>
          )}
          <div>
            <dt>Nhân viên kinh doanh</dt>
            <dd>{me.salesperson ?? 'Chưa phân công'}</dd>
          </div>
        </dl>
        <p className="muted small">Thông tin sai thì báo nhân viên kinh doanh để sửa trong hệ thống.</p>
      </section>

      <section className="panel" aria-labelledby="pw-h">
        <div className="panel-head">
          <h2 id="pw-h">Đổi mật khẩu</h2>
        </div>
        <form className="stack-form" onSubmit={submit}>
          <input type="text" autoComplete="username" value={me.login} readOnly hidden />
          <label className="field">
            <span>Mật khẩu hiện tại</span>
            <input type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} required />
          </label>
          <label className="field">
            <span>Mật khẩu mới, ít nhất {MIN} ký tự</span>
            <input type="password" autoComplete="new-password" minLength={MIN} value={next} onChange={(e) => setNext(e.target.value)} required />
          </label>
          <label className="field">
            <span>Nhập lại mật khẩu mới</span>
            <input type="password" autoComplete="new-password" value={again} onChange={(e) => setAgain(e.target.value)} required />
          </label>
          {local && <p className="form-error" role="alert">{local}</p>}
          {change.isError && <ErrorBlock error={change.error} />}
          {change.isSuccess && (
            <p className="notice" role="status">
              Đã đổi mật khẩu. Các máy khác đang đăng nhập tài khoản này sẽ phải đăng nhập lại.
            </p>
          )}
          <button className="btn primary" type="submit" disabled={change.isPending}>
            {change.isPending ? 'Đang đổi…' : 'Đổi mật khẩu'}
          </button>
        </form>
        <p className="muted small">Quên mật khẩu hiện tại thì gọi nhân viên kinh doanh để được cấp lại.</p>
      </section>

      <button type="button" className="btn secondary" onClick={() => logout.mutate()} disabled={logout.isPending}>
        <Icon name="logout" size={16} />
        Đăng xuất
      </button>
    </div>
  );
}
