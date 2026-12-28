/** Một move đã Done sinh ra từ nút Return của một phiếu (origin_returned_move_id), số lượng theo đơn vị của dòng đơn. */
export interface ReturnMove {
  quantity: number;
  /** location_id.usage và location_dest_id.usage: 'customer' cho biết hàng đi từ khách về hay ra lại khách. */
  from: string | false;
  to: string | false;
  /** "Update quantities on SO/PO": Odoo đã trừ (hoặc cộng lại) số này vào qty_delivered. */
  toRefund: boolean;
}

/**
 * Tách qty_delivered (Odoo đã trừ hàng trả) thành số đã giao tới khách và số khách trả lại.
 * Hàng trả rồi giao lại (Return của phiếu trả) thì bù vào số trả, không tính là giao thêm.
 */
export function splitDelivered(qtyDelivered: number, moves: ReturnMove[]): { delivered: number; returned: number } {
  let delivered = qtyDelivered;
  let returned = 0;
  for (const m of moves) {
    const back = m.to === 'customer' ? -m.quantity : m.from === 'customer' ? m.quantity : 0;
    returned += back;
    if (m.toRefund) delivered += back;
  }
  return { delivered: round(delivered), returned: Math.max(0, round(returned)) };
}

const round = (x: number) => Math.round(x * 1000) / 1000;
