import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { api, qs } from '../lib/api';
import { Empty, ErrorBlock, Icon, Money, Pager, Skeleton } from '../components/ui';
import { fmtDay, fmtMoney } from '../lib/format';
import type { DebtSummary, Invoice, Page } from '../types';

const LIMIT = 20;

function finding(s: DebtSummary): string {
  if (s.overdueCount) {
    return `${s.overdueCount} hóa đơn quá hạn, cũ nhất ${s.oldestOverdueDays} ngày: ${fmtMoney(s.overdueAmount)} cần trả ngay.`;
  }
  if (s.unpaidCount) return `Không có hóa đơn quá hạn. ${s.unpaidCount} hóa đơn còn trong hạn trả.`;
  return `Đã trả hết, tính đến ${fmtDay(s.asOf)}.`;
}

export function DebtPage() {
  const [status, setStatus] = useState<'unpaid' | 'all'>('unpaid');
  const [page, setPage] = useState(1);
  const sum = useQuery({ queryKey: ['debt-summary'], queryFn: () => api.get<DebtSummary>('/debt-summary') });
  const inv = useQuery({
    queryKey: ['invoices', status, page],
    queryFn: () => api.get<Page<Invoice>>(`/invoices${qs({ status, page, limit: LIMIT })}`),
    placeholderData: keepPreviousData,
  });

  const d = sum.data;
  return (
    <div className="page">
      <header className="title-row">
        <div>
          <h1>Công nợ</h1>
          <p className="subline">{d ? (d.overdueCount ? `Tính đến ${fmtDay(d.asOf)}.` : finding(d)) : '\u00a0'}</p>
        </div>
      </header>

      {d && d.overdueCount > 0 && (
        <div className="alert" role="status">
          <Icon name="alert" size={20} />
          <p>
            <strong>{finding(d)}</strong>
          </p>
        </div>
      )}

      <section className="card kpis" aria-label="Tóm tắt công nợ">
        {sum.isPending ? (
          <Skeleton rows={1} />
        ) : sum.isError ? (
          <ErrorBlock error={sum.error} retry={() => void sum.refetch()} />
        ) : (
          <>
            <div className="kpi lead">
              <span className="kpi-label">Còn nợ</span>
              <span className="kpi-value">
                <Money value={sum.data.totalDue} strong />
              </span>
              <span className="kpi-sub">tính đến {fmtDay(sum.data.asOf)}</span>
            </div>
            <div className="kpi">
              <span className="kpi-label">Quá hạn</span>
              <span className={sum.data.overdueAmount ? 'kpi-value negative' : 'kpi-value zero'}>
                <Money value={sum.data.overdueAmount} />
              </span>
              <span className="kpi-sub">{sum.data.overdueCount} hóa đơn</span>
            </div>
            <div className="kpi">
              <span className="kpi-label">Hóa đơn chưa trả</span>
              <span className={sum.data.unpaidCount ? 'kpi-value' : 'kpi-value zero'}>{sum.data.unpaidCount}</span>
              <span className="kpi-sub">gồm cả trả một phần</span>
            </div>
            <div className="kpi">
              <span className="kpi-label">Quá hạn lâu nhất</span>
              <span className={sum.data.oldestOverdueDays ? 'kpi-value' : 'kpi-value zero'}>
                {sum.data.oldestOverdueDays ? (
                  <>
                    {sum.data.oldestOverdueDays}
                    <span className="unit" style={{ fontSize: 16 }}> ngày</span>
                  </>
                ) : (
                  '—'
                )}
              </span>
              <span className="kpi-sub">kể từ hạn trả</span>
            </div>
          </>
        )}
      </section>

      <section aria-labelledby="inv-h">
        <div className="section-head">
          <h2 id="inv-h">Hóa đơn</h2>
          <div className="tabs" role="tablist" aria-label="Lọc hóa đơn">
            {(
              [
                ['unpaid', 'Chưa trả'],
                ['all', 'Tất cả'],
              ] as const
            ).map(([k, label]) => (
              <button
                key={k}
                type="button"
                role="tab"
                aria-selected={status === k}
                onClick={() => {
                  setStatus(k);
                  setPage(1);
                }}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        {inv.isPending ? (
          <Skeleton rows={5} />
        ) : inv.isError ? (
          <ErrorBlock error={inv.error} retry={() => void inv.refetch()} />
        ) : !inv.data.items.length ? (
          <Empty>{status === 'unpaid' ? 'Không còn hóa đơn nào chưa thanh toán.' : 'Chưa có hóa đơn nào.'}</Empty>
        ) : (
          <>
            <table className="table stack invoices-table">
              <thead>
                <tr>
                  <th>Hóa đơn</th>
                  <th className="hide-sm">Ngày</th>
                  <th>Hạn trả</th>
                  <th className="num hide-sm">Tổng</th>
                  <th className="num">Còn nợ</th>
                  <th className="action-col" style={{ width: 96 }}>
                    <span className="sr-only">PDF</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {inv.data.items.map((i) => (
                  <tr key={i.id}>
                    <td className="c-main">
                      <span className="ident-plain code">{i.number}</span>
                      <span className="sub">
                        {i.type === 'refund' ? 'Phiếu trả hàng' : 'Hóa đơn'}
                        {i.origin ? ` · đơn ${i.origin}` : ''}
                      </span>
                    </td>
                    <td className="hide-sm">{fmtDay(i.invoiceDate)}</td>
                    <td className="c-left2" data-label="Hạn">
                      {fmtDay(i.dueDate)}
                      {i.daysOverdue > 0 ? (
                        <span className="sub negative">Quá hạn {i.daysOverdue} ngày</span>
                      ) : (
                        <span className={i.amountDue ? 'sub' : 'sub positive'}>{i.paymentStateLabel}</span>
                      )}
                    </td>
                    <td className="num hide-sm">
                      <Money value={i.amountTotal} />
                    </td>
                    <td className={i.amountDue ? (i.daysOverdue > 0 ? 'num c-end negative' : 'num c-end') : 'num c-end zero'}>
                      <Money value={i.amountDue} strong={i.amountDue > 0} />
                    </td>
                    <td className="action-col c-right2">
                      <a className="btn secondary" href={`/api/invoices/${i.id}/pdf`} download aria-label={`Tải PDF ${i.number}`}>
                        <Icon name="download" size={16} />
                        PDF
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pager page={page} limit={inv.data.limit} total={inv.data.total} noun="hóa đơn" onPage={setPage} />
          </>
        )}
      </section>
    </div>
  );
}
