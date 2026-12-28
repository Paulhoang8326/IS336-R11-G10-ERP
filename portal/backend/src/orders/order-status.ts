/** Trạng thái đơn hiển thị cho khách, ghép từ sale.order + phiếu xuất + tuyến giao (pl_delivery_route). */

export type OrderStatusCode =
  | 'pending'
  | 'confirmed'
  | 'preparing'
  | 'delivering'
  | 'delivered'
  | 'partially_delivered'
  | 'cancelled';

export const STATUS_LABEL: Record<OrderStatusCode, string> = {
  pending: 'Chờ duyệt',
  confirmed: 'Đã xác nhận',
  preparing: 'Đang soạn hàng',
  delivering: 'Đang giao',
  delivered: 'Đã giao',
  partially_delivered: 'Giao thiếu',
  cancelled: 'Đã hủy',
};

/** Chỉ thông tin chuyến liên quan tới khách này: xe, thứ tự điểm của khách, ngày giao. Không có bản đồ tuyến. */
export interface DeliveryInfo {
  vehicle: string;
  stop: number;
  stops: number;
  date: string | null;
}

export interface OrderStatus {
  code: OrderStatusCode;
  label: string;
  delivery?: DeliveryInfo;
  note?: string;
  /** Ngày giao lại (ISO) khi lần giao trước không thành công. */
  redeliveryDate?: string | null;
}

export interface PickingFacts {
  state: string;
  delivery: DeliveryInfo | null;
  /** Lần giao trước không thành công (điều phối bấm Delivery Failed), kèm ngày giao mới của phiếu. */
  failed?: { newDate: string | null } | null;
}

export interface OrderFacts {
  state: string;
  pickings: PickingFacts[];
  /** Có dòng hàng nào giao chưa đủ số đặt (qty_delivered < product_uom_qty). */
  shortDelivered: boolean;
}

function status(code: OrderStatusCode, extra: Partial<OrderStatus> = {}): OrderStatus {
  return { code, label: STATUS_LABEL[code], ...extra };
}

/**
 * Chờ duyệt → Đã xác nhận → Đang soạn hàng → Đang giao (xe, điểm X/Y, ngày) → Đã giao / Giao thiếu.
 *
 * - báo giá (draft/sent): Chờ duyệt; cancel: Đã hủy;
 * - còn phiếu xuất mở đã được xếp vào chuyến của kế hoạch đã xác nhận: Đang giao;
 * - không còn phiếu mở, đã giao ít nhất một phiếu: Đã giao, hoặc Giao thiếu nếu có dòng giao chưa đủ;
 * - phiếu mở từng giao không thành công, chưa vào chuyến mới: nhãn Chờ giao lại, kèm ngày giao mới;
 * - đã giao một phần, phần còn lại (backorder) chưa vào chuyến: Giao thiếu, ghi chú phần còn lại chờ giao;
 * - phiếu mở đã giữ đủ hàng (Ready): Đang soạn hàng; còn lại: Đã xác nhận.
 */
export function orderStatus(o: OrderFacts): OrderStatus {
  if (o.state === 'draft' || o.state === 'sent') return status('pending');
  if (o.state === 'cancel') return status('cancelled');

  const live = o.pickings.filter((p) => p.state !== 'cancel');
  const open = live.filter((p) => p.state !== 'done');
  const done = live.filter((p) => p.state === 'done');

  const onTrip = open.find((p) => p.delivery);
  if (onTrip?.delivery) {
    return status('delivering', {
      delivery: onTrip.delivery,
      ...(done.length ? { note: 'Đã giao một phần, đang giao phần còn lại' } : {}),
    });
  }
  if (done.length && !open.length) return status(o.shortDelivered ? 'partially_delivered' : 'delivered');
  const failed = open.find((p) => p.failed)?.failed;
  const redelivery = { redeliveryDate: failed?.newDate ?? null };
  if (done.length) {
    return status('partially_delivered', {
      note: failed ? 'Phần còn lại giao chưa thành công, đang chờ giao lại' : 'Phần còn lại đang chờ giao',
      ...(failed ? redelivery : {}),
    });
  }
  if (failed) {
    return status('preparing', { label: 'Chờ giao lại', note: 'Lần giao trước chưa thành công', ...redelivery });
  }
  if (open.some((p) => p.state === 'assigned')) return status('preparing');
  return status('confirmed');
}
