export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
}

export interface Me {
  login: string;
  contactName: string;
  customer: { id: number; name: string; ref: string | null; address: string; phone: string | null };
  salesperson: string | null;
}

export type OrderStatusCode =
  | 'pending'
  | 'confirmed'
  | 'preparing'
  | 'delivering'
  | 'delivered'
  | 'partially_delivered'
  | 'cancelled';

export interface OrderStatus {
  code: OrderStatusCode;
  label: string;
  /** Chuyến đang giao, hoặc chuyến đã xếp khi đơn còn đang soạn. */
  delivery?: { vehicle: string; stop: number; stops: number; date: string | null };
  note?: string;
  redeliveryDate?: string | null;
}

export interface OrderSummary {
  id: number;
  name: string;
  /** Lúc đặt đơn, không đổi khi nhân viên xác nhận. */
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
  /** Còn sửa hoặc hủy được: đơn đặt từ portal, NVKD chưa xử lý. */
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
    /** Số khách đã trả lại. */
    returned: number;
    uom: string | null;
    priceUnit: number;
    subtotal: number;
    total: number;
    lots: LotInfo[];
  }[];
  deliveries: { name: string; state: string; scheduledDate: string | null; dateDone: string | null }[];
}

export interface Invoice {
  id: number;
  number: string;
  type: 'invoice' | 'refund';
  invoiceDate: string | null;
  dueDate: string | null;
  origin: string | null;
  amountTotal: number;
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

export interface Product {
  id: number;
  code: string | null;
  name: string;
  uom: string | null;
  listPrice: number;
  category: { id: number; name: string } | null;
  /** Đường dẫn ảnh, null nếu Odoo chưa có ảnh. */
  image: string | null;
  /** null: không quản lý tồn. quantity chỉ có khi còn ít hoặc hết. Giỏ cũ trong sessionStorage có thể thiếu trường này. */
  stock?: { status: 'in' | 'low' | 'out'; quantity: number | null } | null;
  tiers: { minQuantity: number; price: number }[];
}

export interface Category {
  id: number;
  name: string;
  count: number;
}

export interface FrequentProduct {
  product: Product;
  orders: number;
  lastQuantity: number;
  lastOrdered: string;
}

export interface Reorder {
  items: { product: Product; quantity: number }[];
  skipped: number;
}

export interface DeliveryWindow {
  cutoff: string;
  timezone: string;
  beforeCutoff: boolean;
  deliveryDate: string;
  cutoffAt: string;
}
