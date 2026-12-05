import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';
import { api, qs } from '../api';
import { Empty, ErrorBox, Pager, Spinner, StatusBadge } from '../components/ui';
import { deliveryText, fmtDate, fmtMoney } from '../format';
import type { OrderSummary, Page } from '../types';

export function OrdersPage() {
  const [page, setPage] = useState(1);
  const q = useQuery({
    queryKey: ['orders', page],
    queryFn: () => api.get<Page<OrderSummary>>(`/orders${qs({ page, limit: 20 })}`),
    placeholderData: keepPreviousData,
  });

  return (
    <section>
      <div className="page-head">
        <h1>Đơn hàng</h1>
        <Link className="btn primary small" to="/catalog">
          + Đặt hàng
        </Link>
      </div>
      {q.isPending ? (
        <Spinner />
      ) : q.isError ? (
        <ErrorBox error={q.error} retry={() => void q.refetch()} />
      ) : !q.data.items.length ? (
        <Empty>Chưa có đơn hàng nào.</Empty>
      ) : (
        <>
          <ul className="list">
            {q.data.items.map((o) => (
              <li key={o.id}>
                <Link to={`/orders/${o.id}`} className="card order-row">
                  <div className="row-top">
                    <strong>{o.name}</strong>
                    <StatusBadge status={o.status} />
                  </div>
                  <div className="row-meta">
                    <span>Đặt {fmtDate(o.dateOrder)}</span>
                    {o.commitmentDate && <span>Giao dự kiến {fmtDate(o.commitmentDate)}</span>}
                  </div>
                  {deliveryText(o.status) && <div className="row-meta accent">{deliveryText(o.status)}</div>}
                  <div className="row-amount">{fmtMoney(o.amountTotal)}</div>
                </Link>
              </li>
            ))}
          </ul>
          <Pager page={page} limit={q.data.limit} total={q.data.total} onPage={setPage} />
        </>
      )}
    </section>
  );
}
