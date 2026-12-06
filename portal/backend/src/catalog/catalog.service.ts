import { Injectable, NotFoundException } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { Page } from '../common/pagination.dto';
import type { Env } from '../config/env';
import { Many2one, OdooClient, m2oId, m2oName } from '../odoo/odoo.client';
import { ListProductsDto } from './dto/list-products.dto';

interface Product {
  id: number;
  name: string;
  default_code: string | false;
  lst_price: number;
  uom_id: Many2one;
  product_tmpl_id: Many2one;
  categ_id: Many2one;
  /** Tồn có thể bán: tồn kho trừ hàng đã giữ cho đơn khác, mọi kho nội bộ. */
  free_qty: number;
  is_storable: boolean;
  /** Chỉ dùng để biết có ảnh hay không; không trả ra client. */
  image_128?: string | false;
}

interface PricelistItem {
  applied_on: string;
  product_tmpl_id: Many2one;
  product_id: Many2one;
  min_quantity: number;
  fixed_price: number;
  date_start: string | false;
  date_end: string | false;
}

interface SaleLine {
  order_id: Many2one;
  product_id: Many2one;
  product_uom_qty: number;
  create_date: string;
}

export interface CatalogProduct {
  id: number;
  code: string | null;
  name: string;
  uom: string | null;
  listPrice: number;
  category: { id: number; name: string } | null;
  /** Đường dẫn ảnh của portal (ảnh lấy từ Odoo qua backend), null nếu Odoo chưa có ảnh. */
  image: string | null;
  /**
   * Tình trạng hàng, null với sản phẩm không quản lý tồn. Số lượng chỉ trả khi còn ít hoặc hết (quantity), còn nhiều
   * thì chỉ báo "còn hàng".
   */
  stock: { status: 'in' | 'low' | 'out'; quantity: number | null } | null;
  /** Giá sỉ theo bảng giá của khách (dòng giá cố định), từ số lượng tối thiểu. Giá cuối cùng do Odoo tính. */
  tiers: { minQuantity: number; price: number }[];
}

export interface Category {
  id: number;
  name: string;
  count: number;
}

export interface FrequentProduct {
  product: CatalogProduct;
  /** Số đơn có mặt hàng này trong khoảng xét. */
  orders: number;
  lastQuantity: number;
  lastOrdered: string;
}

const PRODUCT_FIELDS = ['name', 'default_code', 'lst_price', 'uom_id', 'product_tmpl_id', 'categ_id', 'free_qty', 'is_storable', 'image_128'];
const SELLABLE: unknown[] = [['sale_ok', '=', true]];
/** Hàng hay mua: xét các dòng đơn trong 180 ngày gần nhất. */
const FREQUENT_DAYS = 180;

/** "All / Gia vị" → "Gia vị". */
function categoryName(full: string): string {
  return full.split(' / ').at(-1) ?? full;
}

@Injectable()
export class CatalogService {
  private readonly lowQty: number;

  constructor(
    private readonly odoo: OdooClient,
    config: ConfigService<Env, true>,
  ) {
    this.lowQty = config.get('STOCK_LOW_QTY', { infer: true });
  }

  async list(partnerId: number, q: ListProductsDto): Promise<Page<CatalogProduct>> {
    const domain: unknown[] = [...SELLABLE];
    const tim = q.q?.trim();
    if (tim) domain.push('|', ['name', 'ilike', tim], ['default_code', 'ilike', tim]);
    if (q.category) domain.push(['categ_id', 'child_of', q.category]);
    const [products, total] = await Promise.all([
      this.odoo.searchRead<Product>('product.product', domain, PRODUCT_FIELDS, {
        limit: q.limit,
        offset: q.offset,
        order: 'categ_id, default_code, name, id',
      }),
      this.odoo.searchCount('product.product', domain),
    ]);
    return { items: await this.shape(partnerId, products), total, page: q.page, limit: q.limit };
  }

  /** Sản phẩm đang bán theo id, giữ thứ tự của ids; id không còn bán thì bỏ. */
  async byIds(partnerId: number, ids: number[]): Promise<CatalogProduct[]> {
    if (!ids.length) return [];
    const products = await this.odoo.searchRead<Product>('product.product', [...SELLABLE, ['id', 'in', ids]], PRODUCT_FIELDS);
    const byId = new Map((await this.shape(partnerId, products)).map((p) => [p.id, p]));
    return ids.map((i) => byId.get(i)).filter((p): p is CatalogProduct => !!p);
  }

  /** Danh mục có hàng đang bán, kèm số sản phẩm. */
  async categories(): Promise<Category[]> {
    const groups = await this.odoo.executeKw<{ categ_id: Many2one; categ_id_count: number }[]>(
      'product.product',
      'read_group',
      [SELLABLE, ['categ_id'], ['categ_id']],
      { lazy: true },
    );
    return groups
      .filter((g) => g.categ_id)
      .map((g) => ({ id: m2oId(g.categ_id)!, name: categoryName(m2oName(g.categ_id)!), count: g.categ_id_count }))
      .sort((a, b) => a.name.localeCompare(b.name, 'vi'));
  }

  /** Hàng khách này hay đặt: dòng đơn (không tính đơn hủy) của chính khách trong 180 ngày, nhiều đơn nhất trước. */
  async frequent(partnerId: number, limit = 12): Promise<FrequentProduct[]> {
    const since = new Date(Date.now() - FREQUENT_DAYS * 86400_000).toISOString().slice(0, 19).replace('T', ' ');
    const lines = await this.odoo.searchRead<SaleLine>(
      'sale.order.line',
      [
        ['order_id.partner_id', 'child_of', partnerId],
        ['state', '!=', 'cancel'],
        ['display_type', '=', false],
        ['create_date', '>=', since],
      ],
      ['order_id', 'product_id', 'product_uom_qty', 'create_date'],
      { order: 'create_date desc, id desc', limit: 1000 },
    );
    const agg = new Map<number, { orders: Set<number>; lastQuantity: number; lastOrdered: string }>();
    for (const l of lines) {
      const pid = m2oId(l.product_id);
      const oid = m2oId(l.order_id);
      if (!pid || !oid) continue;
      const a = agg.get(pid);
      if (a) a.orders.add(oid);
      // Dòng đầu tiên gặp là lần đặt gần nhất (đã sắp xếp giảm dần).
      else agg.set(pid, { orders: new Set([oid]), lastQuantity: l.product_uom_qty, lastOrdered: l.create_date.replace(' ', 'T') + 'Z' });
    }
    const ranked = [...agg.entries()]
      .sort((a, b) => b[1].orders.size - a[1].orders.size || b[1].lastOrdered.localeCompare(a[1].lastOrdered))
      .slice(0, limit * 2);
    const products = new Map((await this.byIds(partnerId, ranked.map(([id]) => id))).map((p) => [p.id, p]));
    return ranked
      .filter(([id]) => products.has(id))
      .slice(0, limit)
      .map(([id, a]) => ({ product: products.get(id)!, orders: a.orders.size, lastQuantity: a.lastQuantity, lastOrdered: a.lastOrdered }));
  }

  /** Ảnh 256px của một sản phẩm đang bán. Không có ảnh hoặc không bán → 404. */
  async image(id: number): Promise<{ content: Buffer; type: string }> {
    const [p] = await this.odoo.searchRead<{ image_256: string | false }>('product.product', [...SELLABLE, ['id', '=', id]], ['image_256'], {
      limit: 1,
    });
    if (!p?.image_256) throw new NotFoundException('Sản phẩm không có ảnh');
    const content = Buffer.from(p.image_256, 'base64');
    return { content, type: sniff(content) };
  }

  private async shape(partnerId: number, products: Product[]): Promise<CatalogProduct[]> {
    const tiers = await this.tiers(partnerId, products);
    return products.map((p) => ({
      id: p.id,
      code: p.default_code || null,
      name: p.name,
      uom: m2oName(p.uom_id),
      listPrice: p.lst_price,
      category: p.categ_id ? { id: m2oId(p.categ_id)!, name: categoryName(m2oName(p.categ_id)!) } : null,
      image: p.image_128 ? `/api/products/${p.id}/image` : null,
      stock: stockOf(p, this.lowQty),
      tiers: tiers.get(p.id) ?? [],
    }));
  }

  private async tiers(partnerId: number, products: Product[]) {
    const kq = new Map<number, { minQuantity: number; price: number }[]>();
    if (!products.length) return kq;
    const [p] = await this.odoo.read<{ property_product_pricelist: Many2one }>('res.partner', [partnerId], ['property_product_pricelist']);
    const pricelist = p && m2oId(p.property_product_pricelist);
    if (!pricelist) return kq;
    const items = await this.odoo.searchRead<PricelistItem>(
      'product.pricelist.item',
      [
        ['pricelist_id', '=', pricelist],
        ['compute_price', '=', 'fixed'],
        '|',
        '&',
        ['applied_on', '=', '1_product'],
        ['product_tmpl_id', 'in', products.map((x) => m2oId(x.product_tmpl_id))],
        '&',
        ['applied_on', '=', '0_product_variant'],
        ['product_id', 'in', products.map((x) => x.id)],
      ],
      ['applied_on', 'product_tmpl_id', 'product_id', 'min_quantity', 'fixed_price', 'date_start', 'date_end'],
      { order: 'min_quantity' },
    );
    const now = new Date().toISOString().slice(0, 19).replace('T', ' ');
    for (const prod of products) {
      const list = items
        .filter((i) => (!i.date_start || i.date_start <= now) && (!i.date_end || i.date_end >= now))
        .filter((i) =>
          i.applied_on === '0_product_variant'
            ? m2oId(i.product_id) === prod.id
            : m2oId(i.product_tmpl_id) === m2oId(prod.product_tmpl_id),
        )
        .map((i) => ({ minQuantity: i.min_quantity, price: i.fixed_price }));
      if (list.length) kq.set(prod.id, list);
    }
    return kq;
  }
}

export function stockOf(p: Pick<Product, 'free_qty' | 'is_storable'>, lowQty: number): CatalogProduct['stock'] {
  if (!p.is_storable) return null;
  const q = Math.max(0, p.free_qty);
  if (q <= 0) return { status: 'out', quantity: 0 };
  if (q <= lowQty) return { status: 'low', quantity: q };
  return { status: 'in', quantity: null };
}

/** Loại ảnh theo vài byte đầu (Odoo lưu ảnh base64 không kèm mimetype). */
export function sniff(b: Buffer): string {
  if (b[0] === 0x89 && b.subarray(1, 4).toString() === 'PNG') return 'image/png';
  if (b[0] === 0xff && b[1] === 0xd8) return 'image/jpeg';
  if (b.subarray(0, 4).toString() === 'RIFF' && b.subarray(8, 12).toString() === 'WEBP') return 'image/webp';
  if (b.subarray(0, 3).toString() === 'GIF') return 'image/gif';
  return 'application/octet-stream';
}
