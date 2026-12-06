import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { api, qs } from '../api';
import { CutoffClock, Empty, ErrorBlock, MiniTrack, Money, Pager, Skeleton, StatusPill } from '../components/ui';
import { useDeliveryWindow } from '../delivery-window';
import { deliveryText, fmtDate, fmtDay } from '../format';
import { isOpen } from '../status';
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
  const { window: w, now } = useDeliveryWindow();

  return (
    <div className="page">
      <header className="title-row">
        <div>
          <h1>Đơn hàng</h1>
          <p className="subline">{q.data ? finding(q.data.items) : ' '}</p>
        </div>
        <Link className="btn primary" to="/catalog">
          Đặt hàng
        </Link>
      </header>

      <div className="split">
        <section className="panel" aria-labelledby="orders-h">
          <div className="panel-head">
            <h2 id="orders-h">Tất cả đơn</h2>
            {q.data && <span className="muted num">{q.data.total} đơn</span>}
          </div>
          {q.isPending ? (
            <Skeleton rows={6} />
          ) : q.isError ? (
            <ErrorBlock error={q.error} retry={() => void q.refetch()} />
          ) : !q.data.items.length ? (
            <Empty>
              Chưa có đơn hàng nào. <Link to="/catalog">Đặt đơn đầu tiên</Link>
            </Empty>
          ) : (
            <>
              <table className="table stack orders-table">
                <thead>
                  <tr>
                    <th>Đơn</th>
                    <th>Tiến độ</th>
                    <th className="hide-sm">Giao dự kiến</th>
                    <th className="num">Tổng tiền</th>
                  </tr>
                </thead>
                <tbody>
                  {q.data.items.map((o) => {
                    const giao = deliveryText(o.status);
                    return (
                      <tr key={o.id} className="clickable" onClick={() => void nav(`/orders/${o.id}`)}>
                        <td className="c-main">
                          <Link to={`/orders/${o.id}`} className="ident">
                            {o.name}
                          </Link>
                          <span className="sub">Đặt {fmtDate(o.dateOrder)}</span>
                        </td>
                        <td className="c-wide">
                          <span className="progress-cell">
                            <MiniTrack code={o.status.code} />
                            <StatusPill status={o.status} />
                          </span>
                          {giao && <span className="sub">{giao}</span>}
                        </td>
                        <td className="hide-sm">
                          {o.status.delivery?.date ? fmtDay(o.status.delivery.date) : fmtDate(o.commitmentDate)}
                        </td>
                        <td className="num c-end">
                          <Money value={o.amountTotal} strong />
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

        <aside className="rail">
          <section className="panel" aria-labelledby="next-h">
            <div className="panel-head">
              <h2 id="next-h">Đơn tiếp theo</h2>
            </div>
            <CutoffClock window={w} now={now} />
            <Link className="btn secondary block" to="/catalog">
              Chọn hàng
            </Link>
          </section>

          <section className="panel" aria-labelledby="debt-h">
            <div className="panel-head">
              <h2 id="debt-h">Công nợ</h2>
              <Link to="/debt" className="link">
                Xem hóa đơn
              </Link>
            </div>
            {debt.isPending ? (
              <Skeleton rows={2} />
            ) : debt.isError ? (
              <ErrorBlock error={debt.error} retry={() => void debt.refetch()} />
            ) : (
              <dl className="kv">
                <div>
                  <dt>Còn nợ</dt>
                  <dd className={debt.data.totalDue ? undefined : 'zero'}>
                    <Money value={debt.data.totalDue} strong />
                  </dd>
                </div>
                <div>
                  <dt>Quá hạn</dt>
                  <dd className={debt.data.overdueAmount ? 'negative' : 'zero'}>
                    <Money value={debt.data.overdueAmount} />
                  </dd>
                </div>
              </dl>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}
