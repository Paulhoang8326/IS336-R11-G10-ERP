import { Injectable, NotFoundException } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { daysBetween, localToday } from '../common/dates';
import { Page } from '../common/pagination.dto';
import type { Env } from '../config/env';
import { Many2one, OdooClient, m2oName } from '../odoo/odoo.client';
import { ListInvoicesDto } from './dto/list-invoices.dto';

interface Move {
  id: number;
  name: string;
  move_type: 'out_invoice' | 'out_refund';
  invoice_date: string | false;
  invoice_date_due: string | false;
  amount_total: number;
  amount_residual: number;
  amount_residual_signed: number;
  payment_state: string;
  invoice_origin: string | false;
  currency_id: Many2one;
}

export interface Invoice {
  id: number;
  number: string;
  type: 'invoice' | 'refund';
  invoiceDate: string | null;
  dueDate: string | null;
  origin: string | null;
  amountTotal: number;
  /** Số còn phải trả, có dấu: credit note (trả hàng) là số âm. */
  amountDue: number;
  paymentState: string;
  paymentStateLabel: string;
  daysOverdue: number;
  currency: string | null;
}

export interface DebtSummary {
  totalDue: number;
  overdueAmount: number;
  unpaidCount: number;
  overdueCount: number;
  oldestOverdueDays: number;
  asOf: string;
  currency: string | null;
}

const PAYMENT_STATE: Record<string, string> = {
  not_paid: 'Chưa thanh toán',
  partial: 'Thanh toán một phần',
  in_payment: 'Đang xử lý thanh toán',
  paid: 'Đã thanh toán',
  reversed: 'Đã đảo',
  blocked: 'Tạm khóa',
  invoicing_legacy: 'Đã thanh toán',
};

const FIELDS = [
  'name',
  'move_type',
  'invoice_date',
  'invoice_date_due',
  'amount_total',
  'amount_residual',
  'amount_residual_signed',
  'payment_state',
  'invoice_origin',
  'currency_id',
];

/** Report hóa đơn đã thử ở giai đoạn 0 (scripts/portal_spike.py, 3g). */
const INVOICE_REPORT = 'account.report_invoice';

@Injectable()
export class InvoicesService {
  constructor(
    private readonly odoo: OdooClient,
    private readonly config: ConfigService<Env, true>,
  ) {}

  /** Hóa đơn và credit note đã post của khách: domain luôn ép theo commercial partner trong JWT. */
  private ownDomain(partnerId: number): unknown[] {
    return [
      ['commercial_partner_id', '=', partnerId],
      ['move_type', 'in', ['out_invoice', 'out_refund']],
      ['state', '=', 'posted'],
    ];
  }

  private today(): string {
    return localToday(new Date(), this.config.get('ORDER_TIMEZONE', { infer: true }));
  }

  async list(partnerId: number, q: ListInvoicesDto): Promise<Page<Invoice>> {
    const domain = [...this.ownDomain(partnerId), ...(q.status === 'unpaid' ? [['amount_residual', '!=', 0]] : [])];
    const [moves, total] = await Promise.all([
      this.odoo.searchRead<Move>('account.move', domain, FIELDS, {
        limit: q.limit,
        offset: q.offset,
        order: q.status === 'unpaid' ? 'invoice_date_due asc, id asc' : 'invoice_date desc, id desc',
      }),
      this.odoo.searchCount('account.move', domain),
    ]);
    const today = this.today();
    return { items: moves.map((m) => this.toInvoice(m, today)), total, page: q.page, limit: q.limit };
  }

  /** Tổng công nợ = tổng amount_residual_signed của hóa đơn/credit note đã post (khớp res.partner.credit). */
  async debtSummary(partnerId: number): Promise<DebtSummary> {
    const moves = await this.odoo.searchRead<Move>(
      'account.move',
      [...this.ownDomain(partnerId), ['amount_residual', '!=', 0]],
      FIELDS,
    );
    const today = this.today();
    const items = moves.map((m) => this.toInvoice(m, today));
    const overdue = items.filter((i) => i.daysOverdue > 0);
    const round = (n: number) => Math.round(n * 100) / 100;
    return {
      totalDue: round(items.reduce((s, i) => s + i.amountDue, 0)),
      overdueAmount: round(overdue.reduce((s, i) => s + i.amountDue, 0)),
      unpaidCount: items.filter((i) => i.type === 'invoice').length,
      overdueCount: overdue.length,
      oldestOverdueDays: Math.max(0, ...overdue.map((i) => i.daysOverdue)),
      asOf: today,
      currency: items[0]?.currency ?? null,
    };
  }

  async pdf(partnerId: number, id: number): Promise<{ filename: string; content: Buffer }> {
    const [m] = await this.odoo.searchRead<Move>('account.move', [['id', '=', id], ...this.ownDomain(partnerId)], ['name'], {
      limit: 1,
    });
    if (!m) throw new NotFoundException('Không tìm thấy hóa đơn');
    const content = await this.odoo.reportPdf(INVOICE_REPORT, m.id);
    return { filename: `${m.name.replace(/[^\w.-]+/g, '_')}.pdf`, content };
  }

  private toInvoice(m: Move, today: string): Invoice {
    const unpaid = m.move_type === 'out_invoice' && m.amount_residual > 0;
    const overdue = unpaid && m.invoice_date_due ? daysBetween(m.invoice_date_due, today) : 0;
    return {
      id: m.id,
      number: m.name,
      type: m.move_type === 'out_refund' ? 'refund' : 'invoice',
      invoiceDate: m.invoice_date || null,
      dueDate: m.invoice_date_due || null,
      origin: m.invoice_origin || null,
      amountTotal: m.move_type === 'out_refund' ? -m.amount_total : m.amount_total,
      amountDue: m.amount_residual_signed,
      paymentState: m.payment_state,
      paymentStateLabel: PAYMENT_STATE[m.payment_state] ?? m.payment_state,
      daysOverdue: Math.max(0, overdue),
      currency: m2oName(m.currency_id),
    };
  }
}
