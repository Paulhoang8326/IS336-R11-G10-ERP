import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { api, qs } from '../api';
import { Empty, ErrorBox, Pager, Spinner } from '../components/ui';
import { fmtDay, fmtMoney } from '../format';
import type { DebtSummary, Invoice, Page } from '../types';

export function DebtPage() {
  const [status, setStatus] = useState<'unpaid' | 'all'>('unpaid');
  const [page, setPage] = useState(1);
  const sum = useQuery({ queryKey: ['debt-summary'], queryFn: () => api.get<DebtSummary>('/debt-summary') });
  const inv = useQuery({
    queryKey: ['invoices', status, page],
    queryFn: () => api.get<Page<Invoice>>(`/invoices${qs({ status, page, limit: 20 })}`),
    placeholderData: keepPreviousData,
  });

  return (
    <section>
      <h1>Công nợ</h1>
      {sum.isPending ? (
        <Spinner />
      ) : sum.isError ? (
        <ErrorBox error={sum.error} retry={() => void sum.refetch()} />
      ) : (
        <div className="stats">
          <div className="card stat">
            <span className="stat-label">Tổng nợ</span>
            <span className="stat-value">{fmtMoney(sum.data.totalDue)}</span>
            <span className="muted small">{sum.data.unpaidCount} hóa đơn chưa trả hết</span>
          </div>
          <div className={`card stat ${sum.data.overdueAmount > 0 ? 'danger' : ''}`}>
            <span className="stat-label">Quá hạn</span>
            <span className="stat-value">{fmtMoney(sum.data.overdueAmount)}</span>
            <span className="muted small">
              {sum.data.overdueCount
                ? `${sum.data.overdueCount} hóa đơn, lâu nhất ${sum.data.oldestOverdueDays} ngày`
                : 'Không có hóa đơn quá hạn'}
            </span>
          </div>
        </div>
      )}

      <div className="segmented" role="tablist">
        {(
          [
            ['unpaid', 'Chưa trả'],
            ['all', 'Tất cả'],
          ] as const
        ).map(([k, label]) => (
          <button
            key={k}
            role="tab"
            aria-selected={status === k}
            className={status === k ? 'active' : undefined}
            onClick={() => {
              setStatus(k);
              setPage(1);
            }}
          >
            {label}
          </button>
        ))}
      </div>

      {inv.isPending ? (
        <Spinner />
      ) : inv.isError ? (
        <ErrorBox error={inv.error} retry={() => void inv.refetch()} />
      ) : !inv.data.items.length ? (
        <Empty>{status === 'unpaid' ? 'Không còn hóa đơn nào chưa thanh toán.' : 'Chưa có hóa đơn.'}</Empty>
      ) : (
        <>
          <ul className="list">
            {inv.data.items.map((i) => (
              <li key={i.id} className="card invoice">
                <div className="row-top">
                  <strong>
                    {i.type === 'refund' ? 'Trả hàng ' : ''}
                    {i.number}
                  </strong>
                  {i.daysOverdue > 0 ? (
                    <span className="badge st-overdue">Quá hạn {i.daysOverdue} ngày</span>
                  ) : (
                    <span className="badge">{i.paymentStateLabel}</span>
                  )}
                </div>
                <div className="row-meta">
                  <span>Ngày {fmtDay(i.invoiceDate)}</span>
                  <span>Hạn {fmtDay(i.dueDate)}</span>
                  {i.origin && <span>Đơn {i.origin}</span>}
                </div>
                <div className="row-meta">
                  <span>Tổng {fmtMoney(i.amountTotal)}</span>
                  <strong>Còn {fmtMoney(i.amountDue)}</strong>
                </div>
                <a className="btn ghost small" href={`/api/invoices/${i.id}/pdf`} download>
                  Tải PDF
                </a>
              </li>
            ))}
          </ul>
          <Pager page={page} limit={inv.data.limit} total={inv.data.total} onPage={setPage} />
        </>
      )}
    </section>
  );
}
