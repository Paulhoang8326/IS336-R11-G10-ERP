import { useQuery } from '@tanstack/react-query';
import { Link, useLocation, useParams } from 'react-router';
import { api } from '../api';
import { ErrorBlock, Icon, Money, Skeleton, StatusPill } from '../components/ui';
import { useReorder } from '../reorder';
import { fmtDate, fmtDateTime, fmtDay, fmtNumber, fmtUom, monthsLeft, splitCode } from '../format';
import { STEPS, stepOf } from '../status';
import type { OrderDetail } from '../types';

/** Một câu nói đơn đang ở đâu, đặt ngay dưới thanh tiến độ. */
function where(o: OrderDetail): string {
  const s = o.status;
  switch (s.code) {
    case 'pending':
      return 'Đang chờ nhân viên kinh doanh duyệt. Giá và ngày giao chính thức được xác nhận khi duyệt.';
    case 'confirmed':
      return `Đã xác nhận, giao dự kiến ${fmtDate(o.commitmentDate)}.`;
    case 'preparing':
      return `Kho đang soạn hàng, giao dự kiến ${fmtDate(o.commitmentDate)}.`;
    case 'delivering': {
      const d = s.delivery;
      return d
        ? `Trên xe ${d.vehicle}, bạn là điểm giao thứ ${d.stop} trong ${d.stops} điểm${d.date ? ` ngày ${fmtDay(d.date)}` : ''}.`
        : 'Đang giao.';
    }
    case 'delivered': {
      const done = o.deliveries.map((d) => d.dateDone).filter(Boolean).sort().at(-1) ?? null;
      return done ? `Đã giao xong lúc ${fmtDateTime(done)}.` : 'Đã giao xong.';
    }
    case 'partially_delivered':
      return s.note ?? 'Có mặt hàng giao chưa đủ.';
    case 'cancelled':
      return 'Đơn đã hủy.';
  }
}

/** Ngày giao thật (phiếu đã xong) hoặc ngày dự kiến. */
function deliveredOn(o: OrderDetail): string {
  const done = o.deliveries.map((d) => d.dateDone).filter(Boolean).sort().at(-1) ?? null;
  if (done) return fmtDate(done);
  if (o.status.delivery?.date) return fmtDay(o.status.delivery.date);
  return fmtDate(o.commitmentDate);
}

export function OrderDetailPage() {
  const { id } = useParams();
  const justPlaced = (useLocation().state as { justPlaced?: boolean } | null)?.justPlaced;
  const q = useQuery({
    queryKey: ['order', id],
    queryFn: () => api.get<OrderDetail>(`/orders/${encodeURIComponent(id ?? '')}`),
  });

  return (
    <div className="page">
      <Link to="/orders" className="back">
        <Icon name="back" size={16} />
        Đơn hàng
      </Link>
      {q.isPending ? (
        <>
          <h1 className="sr-only">Chi tiết đơn</h1>
          <Skeleton rows={8} />
        </>
      ) : q.isError ? (
        <>
          <h1>Chi tiết đơn</h1>
          <ErrorBlock error={q.error} retry={() => void q.refetch()} />
        </>
      ) : (
        <Detail o={q.data} justPlaced={!!justPlaced} />
      )}
    </div>
  );
}

function Detail({ o, justPlaced }: { o: OrderDetail; justPlaced: boolean }) {
  const at = stepOf(o.status.code);
  const shortLines = o.lines.filter((l) => l.delivered > 0 && l.delivered < l.quantity).length;
  const reorder = useReorder();

  return (
    <>
      {justPlaced && (
        <p className="notice" role="status">
          Đã gửi đơn {o.name} cho nhân viên kinh doanh.
        </p>
      )}

      <header className="object-head panel">
        <div>
          <div className="object-title">
            <h1>{o.name}</h1>
            <StatusPill status={o.status} />
          </div>
          <p className="subline">
            Đặt {fmtDateTime(o.dateOrder)} · NVKD {o.salesperson ?? 'chưa phân công'} · {o.lines.length} mặt hàng ·{' '}
            <Money value={o.amountTotal} />
          </p>
        </div>
        <div className="object-side">
          <span className="muted">{o.status.code === 'delivered' || o.status.code === 'partially_delivered' ? 'Đã giao' : 'Giao dự kiến'}</span>
          <strong>{deliveredOn(o)}</strong>
          <button
            type="button"
            className="btn secondary"
            disabled={reorder.isPending}
            onClick={() => reorder.mutate({ id: o.id, name: o.name })}
          >
            <Icon name="repeat" size={16} />
            {reorder.isPending ? 'Đang thêm…' : 'Đặt lại đơn này'}
          </button>
        </div>
      </header>

      {reorder.isError && <ErrorBlock error={reorder.error} />}

      <section className="panel track-panel" aria-labelledby="track-h">
        <h2 id="track-h" className="sr-only">
          Tiến độ
        </h2>
        {at >= 0 ? (
          <ol className="track">
            {STEPS.map((s, i) => (
              <li key={s} className={i < at ? 'done' : i === at ? 'current' : undefined}>
                <span className="track-bar" />
                <span className="track-label">
                  {i === 4 && o.status.code === 'partially_delivered' ? 'Giao thiếu' : s}
                </span>
              </li>
            ))}
          </ol>
        ) : null}
        <p className="track-where">{where(o)}</p>
      </section>

      <div className="split">
        <section className="panel" aria-labelledby="lines-h">
          <div className="panel-head">
            <h2 id="lines-h">Hàng đặt</h2>
            {shortLines > 0 && <span className="pill warning">{shortLines} dòng giao thiếu</span>}
          </div>
          <table className="table stack lines-table">
            <thead>
              <tr>
                <th>Sản phẩm</th>
                <th className="num">Đặt</th>
                <th className="num">Đã giao</th>
                <th className="num hide-sm">Đơn giá</th>
                <th className="num">Thành tiền</th>
              </tr>
            </thead>
            <tbody>
              {o.lines.map((l) => {
                const { code, name } = splitCode(l.product);
                const thieu = l.delivered < l.quantity && l.delivered > 0;
                return (
                  <tr key={l.id}>
                    <td className="c-top">
                      <span className="ident-plain">{name}</span>
                      {code && <span className="sub code">{code}</span>}
                      {l.lots.length > 0 && (
                        <ul className="lots">
                          {l.lots.map((lot, i) => {
                            const m = monthsLeft(lot.expirationDate);
                            return (
                              <li key={`${lot.lot}-${i}`}>
                                <span className="code">{lot.lot || '—'}</span>
                                <span>HSD {fmtDate(lot.expirationDate)}</span>
                                {m !== null && <span className={m < 3 ? 'warn' : 'muted'}>{m < 0 ? 'đã hết hạn' : `còn ${m} tháng`}</span>}
                                <span className="muted">
                                  {fmtNumber(lot.quantity)} {fmtUom(lot.uom)}
                                </span>
                              </li>
                            );
                          })}
                        </ul>
                      )}
                    </td>
                    <td className="num" data-label="Đặt">
                      {fmtNumber(l.quantity)} <span className="unit">{fmtUom(l.uom)}</span>
                    </td>
                    <td className={`num ${thieu ? 'warn' : l.delivered ? '' : 'zero'}`} data-label="Đã giao">
                      {fmtNumber(l.delivered)}
                    </td>
                    <td className="num hide-sm">
                      <Money value={l.priceUnit} />
                    </td>
                    <td className="num c-last">
                      <Money value={l.total} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>

        <aside className="rail">
          <section className="panel" aria-labelledby="sum-h">
            <div className="panel-head">
              <h2 id="sum-h">Thanh toán</h2>
            </div>
            <dl className="kv">
              <div>
                <dt>Tạm tính</dt>
                <dd>
                  <Money value={o.amountUntaxed} />
                </dd>
              </div>
              <div>
                <dt>Thuế</dt>
                <dd>
                  <Money value={o.amountTax} />
                </dd>
              </div>
              <div className="kv-total">
                <dt>Tổng cộng</dt>
                <dd>
                  <Money value={o.amountTotal} strong />
                </dd>
              </div>
            </dl>
          </section>

          <section className="panel" aria-labelledby="ship-h">
            <div className="panel-head">
              <h2 id="ship-h">Phiếu giao</h2>
            </div>
            {o.deliveries.length ? (
              <ul className="rows">
                {o.deliveries.map((d) => (
                  <li key={d.name}>
                    <span className="code">{d.name}</span>
                    <span className="muted">{d.dateDone ? `Giao ${fmtDateTime(d.dateDone)}` : `Dự kiến ${fmtDate(d.scheduledDate)}`}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="muted">Phiếu giao được tạo khi đơn được duyệt.</p>
            )}
          </section>
        </aside>
      </div>
    </>
  );
}
