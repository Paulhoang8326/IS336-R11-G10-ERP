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
  /** Chuyến của phiếu đang giao, hoặc chuyến đã xếp cho phiếu còn đang soạn. */
  delivery?: DeliveryInfo;
  note?: string;
  /** Ngày giao lại (ISO) khi lần giao trước không thành công. */
  redeliveryDate?: string | null;
}

export interface PickingFacts {
  state: string;
  delivery: DeliveryInfo | null;
  /** Kho đã soạn xong trên /scan, đủ hoặc thiếu (pl_pick_state picked/short, module pl_scan_mobile). */
  picked: boolean;
  /** Lần giao trước không thành công (điều phối bấm Delivery Failed), kèm ngày giao mới của phiếu. */
  failed?: { newDate: string | null } | null;
}

export interface OrderFacts {
  state: string;
  pickings: PickingFacts[];
  /** Có dòng hàng nào giao chưa đủ số đặt, tính theo số đã giao tới khách trước khi trừ hàng trả. */
  shortDelivered: boolean;
  /** Khách đã trả lại hàng (phiếu trả đã Done). */
  returned: boolean;
}

function status(code: OrderStatusCode, extra: Partial<OrderStatus> = {}): OrderStatus {
  return { code, label: STATUS_LABEL[code], ...extra };
}

/**
 * Chờ duyệt → Đã xác nhận → Đang soạn hàng → Đang giao (xe, điểm X/Y, ngày) → Đã giao / Giao thiếu.
 *
 * - báo giá (draft/sent): Chờ duyệt; cancel: Đã hủy;
 * - còn phiếu xuất mở đã vào chuyến của kế hoạch đã xác nhận và kho đã soạn xong: Đang giao;
 * - đã giao và không còn thiếu so với số đặt: Đã giao, nhãn "Đã giao, có trả hàng" nếu khách có trả lại (phiếu còn mở
 *   lúc này là hàng đổi);
 * - không còn phiếu mở mà có dòng giao chưa đủ: Giao thiếu, kể cả khi khách có trả hàng;
 * - phiếu mở từng giao không thành công, chưa đi chuyến mới: nhãn Chờ giao lại, kèm ngày giao mới;
 * - đã giao một phần, phần còn lại (backorder) chưa đi: Giao thiếu, ghi chú phần còn lại chờ giao;
 * - phiếu mở đã giữ đủ hàng (Ready) hoặc đã xếp chuyến mà chưa soạn xong: Đang soạn hàng; còn lại: Đã xác nhận.
 *
 * Phiếu soạn ngoài trang /scan không có trạng thái soạn, nên ở "Đang soạn hàng" cho tới khi Validate.
 */
export function orderStatus(o: OrderFacts): OrderStatus {
  if (o.state === 'draft' || o.state === 'sent') return status('pending');
  if (o.state === 'cancel') return status('cancelled');

  const live = o.pickings.filter((p) => p.state !== 'cancel');
  const open = live.filter((p) => p.state !== 'done');
  const done = live.filter((p) => p.state === 'done');

  const onTruck = open.find((p) => p.delivery && p.picked);
  if (onTruck?.delivery) {
    return status('delivering', {
      delivery: onTruck.delivery,
      ...(done.length && o.shortDelivered ? { note: 'Đã giao một phần, đang giao phần còn lại' } : {}),
    });
  }
  if (done.length && !o.shortDelivered) {
    if (!o.returned) return status('delivered');
    return status('delivered', { label: 'Đã giao, có trả hàng', note: 'Có hàng đã trả lại' });
  }
  if (done.length && !open.length) {
    return status('partially_delivered', o.returned ? { note: 'Có mặt hàng giao chưa đủ, có hàng đã trả lại' } : {});
  }
  const failed = open.find((p) => p.failed)?.failed;
  const redelivery = { redeliveryDate: failed?.newDate ?? null };
  if (done.length) {
    const rest = failed ? 'Phần còn lại giao chưa thành công, đang chờ giao lại' : 'Phần còn lại đang chờ giao';
    return status('partially_delivered', {
      note: o.returned ? `${rest}, có hàng đã trả lại` : rest,
      ...(failed ? redelivery : {}),
    });
  }
  const planned = open.find((p) => p.delivery)?.delivery;
  const plan = planned ? { delivery: planned } : {};
  if (failed) {
    return status('preparing', { label: 'Chờ giao lại', note: 'Lần giao trước chưa thành công', ...redelivery, ...plan });
  }
  if (planned || open.some((p) => p.state === 'assigned')) return status('preparing', plan);
  return status('confirmed');
}
