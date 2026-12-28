import { BadRequestException, ConflictException, Injectable, Logger, NotFoundException } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { localToday, toOdooDatetime } from '../common/dates';
import { Page, PaginationDto } from '../common/pagination.dto';
import { CatalogProduct, CatalogService } from '../catalog/catalog.service';
import type { Env } from '../config/env';
import { Many2one, OdooClient, m2oId, m2oName, odooDatetime } from '../odoo/odoo.client';
import { commitmentDate, deliveryWindow } from './delivery-date';
import { CreateOrderDto } from './dto/create-order.dto';
import { OrderDates, pageByPlaced, placedAt, PORTAL_ORIGIN } from './order-date';
import { DeliveryInfo, OrderStatus, orderStatus, PickingFacts } from './order-status';
import { ReturnMove, splitDelivered } from './returns';

interface SaleOrder {
  id: number;
  name: string;
  state: string;
  date_order: string;
  create_date: string;
  commitment_date: string | false;
  amount_untaxed: number;
  amount_tax: number;
  amount_total: number;
  origin: string | false;
  client_order_ref: string | false;
  user_id: Many2one;
}

interface SaleLine {
  id: number;
  order_id: Many2one;
  product_id: Many2one;
  name: string;
  product_uom_qty: number;
  qty_delivered: number;
  product_uom: Many2one;
  price_unit: number;
  price_subtotal: number;
  price_total: number;
}

interface Picking {
  id: number;
  name: string;
  state: string;
  sale_id: Many2one;
  scheduled_date: string | false;
  date_done: string | false;
  backorder_id: Many2one;
  pl_trip_id: Many2one;
  pl_stop_sequence: number;
  pl_failed_date: string | false;
  pl_pick_state: 'picking' | 'short' | 'picked' | false;
}

interface Trip {
  id: number;
  vehicle_id: Many2one;
  date: string | false;
  stop_count: number;
}

interface OdooReturnMove {
  sale_line_id: Many2one;
  quantity: number;
  product_uom: Many2one;
  to_refund: boolean;
  location_usage: string | false;
  location_dest_usage: string | false;
}

interface MoveLine {
  move_id: Many2one;
  lot_id: Many2one;
  quantity: number;
  product_uom_id: Many2one;
  expiration_date: string | false;
  picking_id: Many2one;
}

export interface OrderSummary {
  id: number;
  name: string;
  /** Lúc khách đặt, không đổi khi nhân viên xác nhận đơn (order-date.ts). */
  dateOrder: string | null;
  commitmentDate: string | null;
  amountTotal: number;
  origin: string | null;
  status: OrderStatus;
}

export interface LotInfo {
  lot: string;
  expirationDate: string | null;
  quantity: number;
  uom: string | null;
  delivery: string | null;
}

export interface OrderDetail extends OrderSummary {
  /** Khách còn sửa hoặc hủy được: đơn đặt từ portal, NVKD chưa động tới (báo giá nháp). */
  editable: boolean;
  amountUntaxed: number;
  amountTax: number;
  salesperson: string | null;
  lines: {
    id: number;
    productId: number | null;
    product: string;
    description: string;
    quantity: number;
    /** Số đã giao tới khách, chưa trừ hàng trả. */
    delivered: number;
    /** Số khách đã trả lại (phiếu trả đã Done). */
    returned: number;
    uom: string | null;
    priceUnit: number;
    subtotal: number;
    total: number;
    lots: LotInfo[];
  }[];
  deliveries: { name: string; state: string; scheduledDate: string | null; dateDone: string | null }[];
}

const SO_FIELDS = [
  'name',
  'state',
  'date_order',
  'create_date',
  'commitment_date',
  'amount_untaxed',
  'amount_tax',
  'amount_total',
  'origin',
  'client_order_ref',
  'user_id',
];
const PICKING_STATE: Record<string, string> = {
  draft: 'Nháp',
  waiting: 'Chờ hàng',
  confirmed: 'Chờ hàng',
  assigned: 'Đã giữ hàng',
  done: 'Đã giao',
  cancel: 'Đã hủy',
};

@Injectable()
export class OrdersService {
  private readonly logger = new Logger(OrdersService.name);

  constructor(
    private readonly odoo: OdooClient,
    private readonly config: ConfigService<Env, true>,
    private readonly catalog: CatalogService,
  ) {}

  /** Domain gốc: mọi truy vấn đơn đều ép theo khách trong JWT. */
  private ownDomain(partnerId: number): unknown[] {
    return [['partner_id', 'child_of', partnerId]];
  }

  async list(partnerId: number, q: PaginationDto): Promise<Page<OrderSummary>> {
    const domain = this.ownDomain(partnerId);
    // Giờ đặt lấy từ hai trường khác nhau tùy đơn nên Odoo không sắp và phân trang giúp được: đọc ngày của mọi đơn
    // của khách, chọn trang ở đây rồi mới đọc đủ trường của các đơn trong trang.
    const dates = await this.odoo.searchRead<OrderDates>('sale.order', domain, ['origin', 'date_order', 'create_date']);
    const ids = pageByPlaced(dates, q.offset, q.limit);
    const [read, facts] = await Promise.all([
      ids.length ? this.odoo.searchRead<SaleOrder>('sale.order', [['id', 'in', ids], ...domain], SO_FIELDS) : [],
      this.facts(ids),
    ]);
    const byId = new Map(read.map((o) => [o.id, o]));
    return {
      items: ids.flatMap((id) => byId.get(id) ?? []).map((o) => this.summary(o, facts)),
      total: dates.length,
      page: q.page,
      limit: q.limit,
    };
  }

  async get(partnerId: number, id: number): Promise<OrderDetail> {
    const o = await this.ownOrder(partnerId, id);
    const facts = await this.facts([o.id]);
    const lines = linesOf(facts, o.id);
    const lots = await this.lots(lines.map((l) => l.id));
    return {
      ...this.summary(o, facts),
      editable: isEditable(o),
      amountUntaxed: o.amount_untaxed,
      amountTax: o.amount_tax,
      salesperson: m2oName(o.user_id),
      lines: lines.map((l) => ({
        id: l.id,
        productId: m2oId(l.product_id),
        product: m2oName(l.product_id) ?? l.name,
        description: l.name,
        quantity: l.product_uom_qty,
        ...splitDelivered(l.qty_delivered, facts.returns.get(l.id) ?? []),
        uom: m2oName(l.product_uom),
        priceUnit: l.price_unit,
        subtotal: l.price_subtotal,
        total: l.price_total,
        lots: lots.get(l.id) ?? [],
      })),
      deliveries: pickingsOf(facts, o.id).map((p) => ({
        name: p.name,
        state: PICKING_STATE[p.state] ?? p.state,
        scheduledDate: odooDatetime(p.scheduled_date),
        dateDone: odooDatetime(p.date_done),
      })),
    };
  }

  /** Đặt lại: số lượng theo đơn cũ, sản phẩm lấy lại từ catalog (giá hiện hành, chỉ hàng còn bán). */
  async reorder(partnerId: number, id: number): Promise<{ items: { product: CatalogProduct; quantity: number }[]; skipped: number }> {
    const o = await this.get(partnerId, id);
    const qty = new Map<number, number>();
    for (const l of o.lines) if (l.productId) qty.set(l.productId, (qty.get(l.productId) ?? 0) + l.quantity);
    const products = await this.catalog.byIds(partnerId, [...qty.keys()]);
    return {
      items: products.map((p) => ({ product: p, quantity: qty.get(p.id)! })),
      skipped: qty.size - products.length,
    };
  }

  /** Giờ chốt kế tiếp và ngày giao nếu đặt ngay bây giờ (cùng quy tắc với create). */
  deliveryWindow(now = new Date()) {
    return deliveryWindow(now, ...this.cutoffRule());
  }

  /**
   * Đặt hàng: tạo sale.order ở trạng thái báo giá (draft), giá để Odoo tự tính theo bảng giá của khách.
   * KHÔNG xác nhận đơn: NVKD duyệt trong Odoo (hạn mức nợ, FEFO, lập tuyến giữ nguyên luồng hiện có).
   */
  async create(partnerId: number, dto: CreateOrderDto): Promise<OrderDetail> {
    const qty = await this.checkedLines(dto);
    const ids = [...qty.keys()];
    const salesperson = await this.salesperson(partnerId);
    const tz = this.config.get('ORDER_TIMEZONE', { infer: true });
    const giao = this.nextCommitment();
    const orderId = await this.odoo.create('sale.order', {
      partner_id: partnerId,
      origin: PORTAL_ORIGIN,
      user_id: salesperson ?? false,
      commitment_date: toOdooDatetime(giao.utc),
      order_line: ids.map((pid) => [0, 0, { product_id: pid, product_uom_qty: qty.get(pid) }]),
    });

    const note = dto.note?.trim();
    if (note) await this.postNote(orderId, `Ghi chú của khách (portal): ${note}`, 'ghi chú');
    if (salesperson) await this.activity(orderId, salesperson, note, tz);
    return this.get(partnerId, orderId);
  }

  /**
   * Sửa đơn còn chờ duyệt: thay toàn bộ dòng hàng bằng danh sách mới. Dòng cùng sản phẩm được giữ và đổi số lượng
   * (Odoo tự tính lại giá theo bảng giá và bậc số lượng), dòng bỏ đi bị xóa, sản phẩm mới thêm dòng.
   * Ngày giao không lùi về trước: nếu sửa sau giờ chốt thì ngày giao dời theo giờ chốt như đơn mới.
   */
  async update(partnerId: number, id: number, dto: CreateOrderDto): Promise<OrderDetail> {
    const o = await this.editableOrder(partnerId, id);
    const qty = await this.checkedLines(dto);
    const lines = await this.odoo.searchRead<{ id: number; product_id: Many2one; product_uom_qty: number }>(
      'sale.order.line',
      [['order_id', '=', o.id], ['display_type', '=', false]],
      ['product_id', 'product_uom_qty'],
      { order: 'sequence, id' },
    );
    const cmds: unknown[] = [];
    const kept = new Set<number>();
    for (const l of lines) {
      const pid = m2oId(l.product_id);
      const want = pid ? qty.get(pid) : undefined;
      if (pid && want !== undefined && !kept.has(pid)) {
        kept.add(pid);
        if (Math.abs(want - l.product_uom_qty) > 1e-9) cmds.push([1, l.id, { product_uom_qty: want }]);
      } else {
        cmds.push([2, l.id]);
      }
    }
    for (const [pid, q] of qty) if (!kept.has(pid)) cmds.push([0, 0, { product_id: pid, product_uom_qty: q }]);

    const giao = this.nextCommitment();
    const cu = o.commitment_date ? new Date(odooDatetime(o.commitment_date)!) : null;
    const vals: Record<string, unknown> = {};
    if (cmds.length) vals.order_line = cmds;
    if (!cu || cu < giao.utc) vals.commitment_date = toOdooDatetime(giao.utc);
    if (Object.keys(vals).length) await this.odoo.executeKw('sale.order', 'write', [[o.id], vals]);

    const note = dto.note?.trim();
    const body = [`Khách sửa đơn qua portal: ${qty.size} mặt hàng.`, note ? `Ghi chú: ${note}` : ''].filter(Boolean).join(' ');
    await this.postNote(o.id, body, 'lịch sử sửa đơn');
    return this.get(partnerId, o.id);
  }

  /** Hủy đơn còn chờ duyệt (action_cancel trên báo giá nháp) và đóng việc "Duyệt đơn từ portal" của NVKD. */
  async cancel(partnerId: number, id: number): Promise<OrderDetail> {
    const o = await this.editableOrder(partnerId, id);
    const r = await this.odoo.executeKw<unknown>('sale.order', 'action_cancel', [[o.id]]);
    // Báo giá nháp hủy thẳng; nếu Odoo trả về wizard (đơn đã gửi/đã xác nhận) thì không hủy được ở đây.
    if (r && typeof r === 'object') throw new ConflictException('Đơn đã được xử lý, liên hệ nhân viên kinh doanh để hủy');
    await this.postNote(o.id, 'Khách đã hủy đơn qua portal.', 'lịch sử hủy đơn');
    await this.odoo
      .executeKw('sale.order', 'activity_feedback', [[o.id], ['mail.mail_activity_data_todo']], { feedback: 'Khách đã hủy đơn qua portal' })
      .catch((e: Error) => this.logger.warn(`Không đóng được activity của đơn ${o.id}: ${e.message}`));
    return this.get(partnerId, o.id);
  }

  // ------------------------------------------------------------------ nội bộ

  /** Một đơn của chính khách; đơn không có hoặc của khách khác đều là 404. */
  private async ownOrder(partnerId: number, id: number): Promise<SaleOrder> {
    const [o] = await this.odoo.searchRead<SaleOrder>('sale.order', [['id', '=', id], ...this.ownDomain(partnerId)], SO_FIELDS, {
      limit: 1,
    });
    if (!o) throw new NotFoundException('Không tìm thấy đơn hàng');
    return o;
  }

  /** Ghi một dòng vào lịch sử đơn (chatter). Lỗi chỉ ghi log: thao tác chính trên đơn đã xong. */
  private async postNote(orderId: number, body: string, what: string): Promise<void> {
    await this.odoo
      .executeKw('sale.order', 'message_post', [[orderId]], { body })
      .catch((e: Error) => this.logger.warn(`Không ghi được ${what} cho đơn ${orderId}: ${e.message}`));
  }

  /** Giờ chốt, múi giờ và giờ giao trong cấu hình, theo thứ tự deliveryWindow và commitmentDate nhận. */
  private cutoffRule(): [cutoff: string, timezone: string, deliveryHour: number] {
    return [
      this.config.get('ORDER_CUTOFF', { infer: true }),
      this.config.get('ORDER_TIMEZONE', { infer: true }),
      this.config.get('DELIVERY_HOUR', { infer: true }),
    ];
  }

  /** Đơn của chính khách và còn sửa được; đơn khách khác → 404, đơn đã xử lý → 409. */
  private async editableOrder(partnerId: number, id: number): Promise<SaleOrder> {
    const o = await this.ownOrder(partnerId, id);
    if (!isEditable(o)) {
      throw new ConflictException('Đơn đã được nhân viên kinh doanh xử lý, không sửa hay hủy trên portal được nữa');
    }
    return o;
  }

  /** Gộp số lượng theo sản phẩm và kiểm mọi sản phẩm còn bán. */
  private async checkedLines(dto: CreateOrderDto): Promise<Map<number, number>> {
    const qty = new Map<number, number>();
    for (const l of dto.lines) qty.set(l.productId, Math.round(((qty.get(l.productId) ?? 0) + l.quantity) * 1000) / 1000);
    const ids = [...qty.keys()];
    const products = await this.odoo.searchRead<{ id: number }>(
      'product.product',
      [['id', 'in', ids], ['sale_ok', '=', true]],
      ['id'],
    );
    const ok = new Set(products.map((p) => p.id));
    const sai = ids.filter((i) => !ok.has(i));
    if (sai.length) throw new BadRequestException(`Sản phẩm không có hoặc không còn bán: ${sai.join(', ')}`);
    return qty;
  }

  private nextCommitment() {
    return commitmentDate(new Date(), ...this.cutoffRule());
  }

  private async salesperson(partnerId: number): Promise<number | null> {
    const [p] = await this.odoo.read<{ user_id: Many2one }>('res.partner', [partnerId], ['user_id']);
    const own = p && m2oId(p.user_id);
    if (own) return own;
    const login = this.config.get('DEFAULT_SALESPERSON_LOGIN', { infer: true });
    if (!login) return null;
    const [u] = await this.odoo.searchRead<{ id: number }>('res.users', [['login', '=', login], ['share', '=', false]], ['id'], {
      limit: 1,
    });
    if (!u) this.logger.warn(`DEFAULT_SALESPERSON_LOGIN=${login} không phải user nội bộ đang hoạt động`);
    return u?.id ?? null;
  }

  /**
   * Activity "Duyệt đơn từ portal" cho NVKD, qua sale.order.activity_schedule: hàm này tự tra loại activity và model
   * bằng quyền hệ thống (user kỹ thuật không đọc được ir.model / ir.model.data). Lỗi thì chỉ ghi log: đơn đã tạo xong.
   */
  private async activity(orderId: number, userId: number, note: string | undefined, tz: string): Promise<void> {
    try {
      await this.odoo.executeKw('sale.order', 'activity_schedule', [[orderId]], {
        act_type_xmlid: 'mail.mail_activity_data_todo',
        summary: 'Duyệt đơn từ portal',
        note: note ? `Ghi chú của khách: ${note}` : '',
        user_id: userId,
        date_deadline: localToday(new Date(), tz),
      });
    } catch (e) {
      this.logger.warn(`Không tạo được activity cho đơn ${orderId}: ${(e as Error).message}`);
    }
  }

  private summary(o: SaleOrder, facts: Facts): OrderSummary {
    const pickings: PickingFacts[] = pickingsOf(facts, o.id).map((p) => ({
      state: p.state,
      delivery: this.deliveryInfo(p, facts.trips),
      picked: p.pl_pick_state === 'picked' || p.pl_pick_state === 'short',
      failed: p.pl_failed_date ? { newDate: odooDatetime(p.scheduled_date) } : null,
    }));
    const lines = linesOf(facts, o.id).map((l) => ({
      ordered: l.product_uom_qty,
      ...splitDelivered(l.qty_delivered, facts.returns.get(l.id) ?? []),
    }));
    return {
      id: o.id,
      name: o.name,
      dateOrder: odooDatetime(placedAt(o)),
      commitmentDate: odooDatetime(o.commitment_date),
      amountTotal: o.amount_total,
      origin: o.origin || null,
      status: orderStatus({
        state: o.state,
        pickings,
        shortDelivered: lines.some((l) => l.delivered + 1e-6 < l.ordered),
        returned: lines.some((l) => l.returned > 0),
      }),
    };
  }

  private deliveryInfo(p: Picking, trips: Map<number, Trip>): DeliveryInfo | null {
    const trip = trips.get(m2oId(p.pl_trip_id) ?? -1);
    if (!trip) return null;
    return {
      vehicle: m2oName(trip.vehicle_id) ?? '',
      stop: p.pl_stop_sequence,
      stops: trip.stop_count,
      date: trip.date || null,
    };
  }

  /** Dòng hàng, hàng trả, phiếu xuất và chuyến của các đơn (đã thuộc khách, do caller lọc). */
  private async facts(orderIds: number[]): Promise<Facts> {
    if (!orderIds.length) return { lines: [], returns: new Map(), pickings: [], trips: new Map() };
    const [lines, pickings, moves] = await Promise.all([
      this.odoo.searchRead<SaleLine>(
        'sale.order.line',
        [['order_id', 'in', orderIds], ['display_type', '=', false]],
        ['order_id', 'product_id', 'name', 'product_uom_qty', 'qty_delivered', 'product_uom', 'price_unit', 'price_subtotal', 'price_total'],
        { order: 'order_id, sequence, id' },
      ),
      this.odoo.searchRead<Picking>(
        'stock.picking',
        [['sale_id', 'in', orderIds], ['picking_type_code', '=', 'outgoing']],
        ['name', 'state', 'sale_id', 'scheduled_date', 'date_done', 'backorder_id', 'pl_trip_id', 'pl_stop_sequence', 'pl_failed_date', 'pl_pick_state'],
        { order: 'id' },
      ),
      this.odoo.searchRead<OdooReturnMove>(
        'stock.move',
        [['sale_line_id.order_id', 'in', orderIds], ['origin_returned_move_id', '!=', false], ['state', '=', 'done']],
        ['sale_line_id', 'quantity', 'product_uom', 'to_refund', 'location_usage', 'location_dest_usage'],
      ),
    ]);
    const tripIds = [...new Set(pickings.map((p) => m2oId(p.pl_trip_id)).filter((x): x is number => !!x))];
    const trips = await this.odoo.read<Trip>('pl.delivery.trip', tripIds, ['vehicle_id', 'date', 'stop_count']);
    return { lines, returns: await this.returns(lines, moves), pickings, trips: new Map(trips.map((t) => [t.id, t])) };
  }

  /** Move trả hàng theo từng dòng đơn, số lượng đổi về đơn vị của dòng (dòng bán theo thùng, move tính theo chai). */
  private async returns(lines: SaleLine[], moves: OdooReturnMove[]): Promise<Map<number, ReturnMove[]>> {
    const kq = new Map<number, ReturnMove[]>();
    if (!moves.length) return kq;
    const uomOfLine = new Map(lines.map((l) => [l.id, m2oId(l.product_uom)]));
    const uomIds = [...new Set([...moves.map((m) => m2oId(m.product_uom)), ...uomOfLine.values()])].filter((x) => x !== null);
    const uoms = await this.odoo.read<{ id: number; factor: number }>('uom.uom', uomIds, ['factor']);
    const factor = new Map(uoms.map((u) => [u.id, u.factor]));
    for (const m of moves) {
      const lineId = m2oId(m.sale_line_id);
      if (!lineId) continue;
      const lineFactor = factor.get(uomOfLine.get(lineId) ?? -1) ?? 1;
      const moveFactor = factor.get(m2oId(m.product_uom) ?? -1) ?? 1;
      const list = kq.get(lineId) ?? [];
      list.push({
        quantity: (m.quantity / moveFactor) * lineFactor,
        from: m.location_usage,
        to: m.location_dest_usage,
        toRefund: m.to_refund,
      });
      kq.set(lineId, list);
    }
    return kq;
  }

  /** Lô và hạn dùng đã giao cho từng dòng đơn: stock.move.line đã done của các move giao tới khách (không kể phiếu trả). */
  private async lots(lineIds: number[]): Promise<Map<number, LotInfo[]>> {
    const kq = new Map<number, LotInfo[]>();
    if (!lineIds.length) return kq;
    const moves = await this.odoo.searchRead<{ id: number; sale_line_id: Many2one }>(
      'stock.move',
      [['sale_line_id', 'in', lineIds], ['state', '!=', 'cancel'], ['location_dest_id.usage', '=', 'customer']],
      ['sale_line_id'],
    );
    const lineOfMove = new Map(moves.map((m) => [m.id, m2oId(m.sale_line_id)]));
    if (!moves.length) return kq;
    const mls = await this.odoo.searchRead<MoveLine>(
      'stock.move.line',
      [['move_id', 'in', moves.map((m) => m.id)], ['state', '=', 'done']],
      ['move_id', 'lot_id', 'quantity', 'product_uom_id', 'expiration_date', 'picking_id'],
      { order: 'id' },
    );
    for (const ml of mls) {
      const lineId = lineOfMove.get(m2oId(ml.move_id) ?? -1);
      if (!lineId) continue;
      const list = kq.get(lineId) ?? [];
      list.push({
        lot: m2oName(ml.lot_id) ?? '',
        expirationDate: odooDatetime(ml.expiration_date),
        quantity: ml.quantity,
        uom: m2oName(ml.product_uom_id),
        delivery: m2oName(ml.picking_id),
      });
      kq.set(lineId, list);
    }
    return kq;
  }
}

/** Đơn khách tự đặt trên portal và còn là báo giá nháp: NVKD chưa gửi, chưa xác nhận. */
export function isEditable(o: Pick<SaleOrder, 'state' | 'origin'>): boolean {
  return o.state === 'draft' && o.origin === PORTAL_ORIGIN;
}

interface Facts {
  lines: SaleLine[];
  /** Move trả hàng đã Done theo id dòng đơn. */
  returns: Map<number, ReturnMove[]>;
  pickings: Picking[];
  trips: Map<number, Trip>;
}

const linesOf = (f: Facts, orderId: number) => f.lines.filter((l) => m2oId(l.order_id) === orderId);
const pickingsOf = (f: Facts, orderId: number) => f.pickings.filter((p) => m2oId(p.sale_id) === orderId);
