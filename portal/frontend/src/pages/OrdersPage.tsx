import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { api, qs } from '../lib/api';
import { Empty, ErrorBlock, Icon, MiniTrack, Money, Pager, Skeleton, StatusPill } from '../components/ui';
import { deliveryText, fmtDate, fmtDay } from '../lib/format';
import { isOpen } from '../lib/status';
import type { DebtSummary, OrderSummary, Page } from '../types';

const LIMIT = 20;

/** Câu đầu trang: điều cần biết nhất về các đơn đang hiện. */
function finding(items: OrderSummary[]): string {
  const giao = items.filter((o) => o.status.code === 'delivering');
  if (giao.length) {
    const o = giao[0];
    return `${o.name} đang trên xe ${o.status.delivery?.vehicle ?? ''}, điểm ${o.status.delivery?.stop}/${o.status.delivery?.stops}.`;
  }
  const cho = items.filter((o) => o.status.code === 'pending');
  if (cho.length) return `${cho.length} đơn đang chờ nhân viên kinh doanh duyệt.`;
  const mo = items.filter((o) => isOpen(o.status.code));
  if (mo.length) return `${mo.length} đơn đang được chuẩn bị.`;
  return 'Không có đơn nào đang chờ giao.';
}

export function OrdersPage() {
  const [page, setPage] = useState(1);
  const nav = useNavigate();
  const q = useQuery({
    queryKey: ['orders', page],
    queryFn: () => api.get<Page<OrderSummary>>(`/orders${qs({ page, limit: LIMIT })}`),
    placeholderData: keepPreviousData,
  });
  const debt = useQuery({ queryKey: ['debt-summary'], queryFn: () => api.get<DebtSummary>('/debt-summary') });

  return (
    <div className="page">
      <header className="title-row">
        <div>
          <h1>Đơn hàng</h1>
          <p className="subline">{q.data ? finding(q.data.items) : '\u00a0'}</p>
        </div>
        <Link className="btn primary big" to="/">
          Đặt đơn mới
        </Link>
      </header>

      <section aria-labelledby="orders-h">
        <div className="section-head">
          <h2 id="orders-h">Tất cả đơn{q.data ? <span className="muted" style={{ fontWeight: 400 }}> · {q.data.total}</span> : null}</h2>
          {debt.data && (
            <Link to="/debt" className={debt.data.overdueAmount ? 'link negative' : 'link'}>
              {debt.data.overdueAmount ? (
                <>
                  Quá hạn <Money value={debt.data.overdueAmount} />, xem công nợ
                </>
              ) : (
                <>
                  Công nợ <Money value={debt.data.totalDue} />, không có hóa đơn quá hạn
                </>
              )}
            </Link>
          )}
        </div>
        {q.isPending ? (
          <Skeleton rows={6} />
        ) : q.isError ? (
          <ErrorBlock error={q.error} retry={() => void q.refetch()} />
        ) : !q.data.items.length ? (
          <Empty>
            Chưa có đơn hàng nào. <Link to="/">Đặt đơn đầu tiên</Link>
          </Empty>
        ) : (
          <>
            <table className="table stack orders-table">
              <thead>
                <tr>
                  <th>Đơn</th>
                  <th className="hide-sm">Ngày đặt</th>
                  <th>Tiến độ</th>
                  <th className="hide-sm">Giao</th>
                  <th className="num">Tổng tiền</th>
                  <th className="hide-sm" aria-hidden="true" />
                </tr>
              </thead>
              <tbody>
                {q.data.items.map((o) => {
                  const giao = deliveryText(o.status);
                  const cancelled = o.status.code === 'cancelled';
                  return (
                    <tr key={o.id} className={cancelled ? 'clickable muted-row' : 'clickable'} onClick={() => void nav(`/orders/${o.id}`)}>
                      <td className="c-main">
                        <Link to={`/orders/${o.id}`} className="ident">
                          {o.name}
                        </Link>
                        <span className="sub hide-lg">Đặt {fmtDate(o.dateOrder)}</span>
                      </td>
                      <td className="hide-sm">{fmtDate(o.dateOrder)}</td>
                      <td className="c-wide">
                        <span className="progress-cell">
                          <MiniTrack code={o.status.code} />
                          <StatusPill status={o.status} />
                        </span>
                        {giao && <span className="sub">{giao}</span>}
                      </td>
                      <td className="hide-sm">
                        {cancelled ? '—' : o.status.delivery?.date ? fmtDay(o.status.delivery.date) : fmtDate(o.commitmentDate)}
                      </td>
                      <td className="num c-end">
                        <Money value={o.amountTotal} strong={!cancelled} />
                      </td>
                      <td className="hide-sm" style={{ width: 24, color: 'var(--muted)' }}>
                        <Icon name="chevron" size={16} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <Pager page={page} limit={q.data.limit} total={q.data.total} noun="đơn" onPage={setPage} />
          </>
        )}
      </section>
    </div>
  );
}
