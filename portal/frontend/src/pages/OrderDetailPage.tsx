import { useQuery } from '@tanstack/react-query';
import { Link, useLocation, useParams } from 'react-router';
import { api } from '../api';
import { ErrorBox, Spinner, StatusBadge } from '../components/ui';
import { deliveryText, fmtDate, fmtDateTime, fmtMoney, fmtNumber } from '../format';
import type { OrderDetail } from '../types';

export function OrderDetailPage() {
  const { id } = useParams();
  const justPlaced = (useLocation().state as { justPlaced?: boolean } | null)?.justPlaced;
  const q = useQuery({
    queryKey: ['order', id],
    queryFn: () => api.get<OrderDetail>(`/orders/${encodeURIComponent(id ?? '')}`),
  });

  if (q.isPending) return <Spinner />;
  if (q.isError) return <ErrorBox error={q.error} retry={() => void q.refetch()} />;
  const o = q.data;
  const giao = deliveryText(o.status);

  return (
    <section>
      <Link to="/orders" className="back">
        ‹ Đơn hàng
      </Link>
      {justPlaced && (
        <div className="alert success" role="status">
          Đã gửi đơn {o.name}. Đơn đang chờ nhân viên kinh doanh duyệt; giá và ngày giao chính thức sẽ được xác nhận
          khi duyệt.
        </div>
      )}
      <div className="card">
        <div className="row-top">
          <h1>{o.name}</h1>
          <StatusBadge status={o.status} />
        </div>
        <dl className="facts">
          <dt>Ngày đặt</dt>
          <dd>{fmtDateTime(o.dateOrder)}</dd>
          <dt>Giao dự kiến</dt>
          <dd>{fmtDate(o.commitmentDate)}</dd>
          {giao && (
            <>
              <dt>Chuyến giao</dt>
              <dd className="accent">{giao}</dd>
            </>
          )}
          {o.status.note && (
            <>
              <dt>Ghi chú</dt>
              <dd>{o.status.note}</dd>
            </>
          )}
          {o.salesperson && (
            <>
              <dt>NV kinh doanh</dt>
              <dd>{o.salesperson}</dd>
            </>
          )}
        </dl>
      </div>

      <h2>Hàng đặt</h2>
      <ul className="list">
        {o.lines.map((l) => (
          <li key={l.id} className="card line">
            <div className="line-name">{l.product}</div>
            <div className="row-meta">
              <span>
                Đặt {fmtNumber(l.quantity)} {l.uom ?? ''}
              </span>
              <span className={l.delivered < l.quantity && l.delivered > 0 ? 'warn' : undefined}>
                Đã giao {fmtNumber(l.delivered)}
              </span>
              <span>{fmtMoney(l.priceUnit)}/đv</span>
            </div>
            {l.lots.length > 0 && (
              <table className="lots">
                <thead>
                  <tr>
                    <th>Lô</th>
                    <th>Hạn dùng</th>
                    <th className="num">SL</th>
                  </tr>
                </thead>
                <tbody>
                  {l.lots.map((lot, i) => (
                    <tr key={`${lot.lot}-${i}`}>
                      <td>{lot.lot || '—'}</td>
                      <td>{fmtDate(lot.expirationDate)}</td>
                      <td className="num">
                        {fmtNumber(lot.quantity)} {lot.uom ?? ''}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <div className="row-amount">{fmtMoney(l.total)}</div>
          </li>
        ))}
      </ul>

      <div className="card totals">
        <div>
          <span>Tạm tính</span>
          <span>{fmtMoney(o.amountUntaxed)}</span>
        </div>
        <div>
          <span>Thuế</span>
          <span>{fmtMoney(o.amountTax)}</span>
        </div>
        <div className="grand">
          <span>Tổng cộng</span>
          <span>{fmtMoney(o.amountTotal)}</span>
        </div>
      </div>

      {o.deliveries.length > 0 && (
        <>
          <h2>Phiếu giao</h2>
          <ul className="list">
            {o.deliveries.map((d) => (
              <li key={d.name} className="card row-meta">
                <strong>{d.name}</strong>
                <span>{d.state}</span>
                <span>{d.dateDone ? `Giao ${fmtDateTime(d.dateDone)}` : `Dự kiến ${fmtDate(d.scheduledDate)}`}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
