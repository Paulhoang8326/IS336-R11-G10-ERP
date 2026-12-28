import { useQuery } from '@tanstack/react-query';
import { Link, useLocation, useParams } from 'react-router';
import { api } from '../lib/api';
import { ErrorBlock, Icon, Money, ProductName, Skeleton, StatusPill } from '../components/ui';
import { useCancelOrder, useEditOrder, useReorder } from '../orders/actions';
import { fmtDate, fmtDateTime, fmtDay, fmtNumber, fmtUom, monthsLeft, splitCode } from '../lib/format';
import { STEPS, stepOf } from '../lib/status';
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
      if (s.redeliveryDate) return `${s.note}, giao lại dự kiến ${fmtDate(s.redeliveryDate)}.`;
      return `Kho đang soạn hàng, giao dự kiến ${s.delivery?.date ? fmtDay(s.delivery.date) : fmtDate(o.commitmentDate)}.`;
    case 'delivering': {
      const d = s.delivery;
      return d
        ? `Trên xe ${d.vehicle}, bạn là điểm giao thứ ${d.stop} trong ${d.stops} điểm${d.date ? ` ngày ${fmtDay(d.date)}` : ''}.`
        : 'Đang giao.';
    }
    case 'delivered': {
      const done = o.deliveries.map((d) => d.dateDone).filter(Boolean).sort().at(-1) ?? null;
      const giao = done ? `Đã giao xong lúc ${fmtDateTime(done)}.` : 'Đã giao xong.';
      return s.note ? `${giao} ${s.note}.` : giao;
    }
    case 'partially_delivered':
      return `${s.note ?? 'Có mặt hàng giao chưa đủ'}.`;
    case 'cancelled':
      return 'Đơn đã hủy.';
  }
}

/** Ngày giao thật (phiếu đã xong) hoặc ngày dự kiến. */
function deliveredOn(o: OrderDetail): string {
  const done = o.deliveries.map((d) => d.dateDone).filter(Boolean).sort().at(-1) ?? null;
  if (done) return fmtDate(done);
  if (o.status.delivery?.date) return fmtDay(o.status.delivery.date);
  if (o.status.redeliveryDate) return fmtDate(o.status.redeliveryDate);
  return fmtDate(o.commitmentDate);
}

export function OrderDetailPage() {
  const { id } = useParams();
  const st = useLocation().state as { justPlaced?: boolean; justEdited?: boolean } | null;
  const q = useQuery({
    queryKey: ['order', id],
    queryFn: () => api.get<OrderDetail>(`/orders/${encodeURIComponent(id ?? '')}`),
  });

  return (
    <div className="page sheet">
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
        <Detail o={q.data} justPlaced={!!st?.justPlaced} justEdited={!!st?.justEdited} />
      )}
    </div>
  );
}

function Detail({ o, justPlaced, justEdited }: { o: OrderDetail; justPlaced: boolean; justEdited: boolean }) {
  const at = stepOf(o.status.code);
  const shortLines = o.lines.filter((l) => l.delivered > 0 && l.delivered < l.quantity).length;
  const reorder = useReorder();
  const editOrder = useEditOrder();
  const cancel = useCancelOrder();
  const busy = reorder.isPending || editOrder.isPending || cancel.isPending;

  return (
    <>
      {justPlaced && o.editable && (
        <p className="notice" role="status">
          Đã gửi đơn {o.name} cho nhân viên kinh doanh. Trước khi được duyệt, bạn vẫn sửa hoặc hủy được đơn.
        </p>
      )}
      {justEdited && o.status.code === 'pending' && (
        <p className="notice" role="status">
          Đã lưu thay đổi của đơn {o.name}. Nhân viên kinh doanh sẽ duyệt theo nội dung mới.
        </p>
      )}
      {cancel.isSuccess && cancel.data && (
        <p className="notice" role="status">
          Đã hủy đơn {o.name}.
        </p>
      )}

      <header className="object-head">
        <div>
          <p className="eyebrow">PHIẾU ĐẶT HÀNG</p>
          <div className="object-title">
            <h1>{o.name}</h1>
            <StatusPill status={o.status} />
          </div>
        </div>
        {o.editable ? (
          <div className="object-actions">
            <button type="button" className="btn secondary" disabled={busy} onClick={() => editOrder.mutate({ id: o.id, name: o.name })}>
              <Icon name="edit" size={16} />
              {editOrder.isPending ? 'Đang mở…' : 'Sửa đơn'}
            </button>
            <button type="button" className="btn text danger" disabled={busy} onClick={() => cancel.mutate({ id: o.id, name: o.name })}>
              {cancel.isPending ? 'Đang hủy…' : 'Hủy đơn'}
            </button>
          </div>
        ) : (
          <div className="object-actions">
            <button type="button" className="btn secondary" disabled={busy} onClick={() => reorder.mutate({ id: o.id, name: o.name })}>
              <Icon name="repeat" size={16} />
              {reorder.isPending ? 'Đang thêm…' : 'Đặt lại đơn này'}
            </button>
          </div>
        )}
      </header>

      <dl className="facts">
        <div>
          <dt>Đặt lúc</dt>
          <dd>{fmtDateTime(o.dateOrder)}</dd>
        </div>
        <div>
          <dt>Nhân viên kinh doanh</dt>
          <dd>{o.salesperson ?? 'Chưa phân công'}</dd>
        </div>
        <div>
          <dt>{o.status.code === 'delivered' || o.status.code === 'partially_delivered' ? 'Đã giao' : 'Giao dự kiến'}</dt>
          <dd>{o.status.code === 'pending' && !o.commitmentDate ? 'Chốt ngày khi duyệt' : deliveredOn(o)}</dd>
        </div>
        <div>
          <dt>Phiếu giao</dt>
          <dd>
            {o.deliveries.length
              ? o.deliveries.map((d) => (
                  <span key={d.name} className="code" style={{ display: 'block' }}>
                    {d.name} <span className="muted">· {d.dateDone ? `giao ${fmtDateTime(d.dateDone)}` : `dự kiến ${fmtDate(d.scheduledDate)}`}</span>
                  </span>
                ))
              : 'Tạo khi đơn được duyệt'}
          </dd>
        </div>
      </dl>

      {o.status.code === 'pending' && !o.editable && (
        <p className="muted small" style={{ marginTop: 12 }}>
          Đơn này nhân viên kinh doanh đang xử lý. Cần sửa hoặc hủy thì gọi {o.salesperson ?? 'nhân viên kinh doanh'}.
        </p>
      )}
      {[reorder, editOrder, cancel].map((m, i) => m.isError && <ErrorBlock key={i} error={m.error} />)}

      <section className="track-section" aria-labelledby="track-h">
        <h2 id="track-h" className="sr-only">
          Tiến độ
        </h2>
        {at >= 0 ? (
          <ol className="track">
            {STEPS.map((s, i) => (
              <li key={s} className={i < at ? 'done' : i === at ? 'current' : undefined}>
                <span className="track-bar" />
                <span className="track-label">{i === 4 && o.status.code === 'partially_delivered' ? 'Giao thiếu' : s}</span>
              </li>
            ))}
          </ol>
        ) : null}
        <p className="track-where">{where(o)}</p>
      </section>

      <section aria-labelledby="lines-h">
        <div className="section-head">
          <h2 id="lines-h">Hàng đặt · {o.lines.length} dòng</h2>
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
                    <ProductName name={name} />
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
                    {l.returned > 0 && <span className="sub">trả lại {fmtNumber(l.returned)}</span>}
                  </td>
                  <td className="num hide-sm">
                    <Money value={l.priceUnit} />
                  </td>
                  <td className="num c-last">
                    <Money value={l.total} strong />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>

        <dl className="kv totals">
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
    </>
  );
}
