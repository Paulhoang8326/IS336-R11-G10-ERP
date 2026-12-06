import { Injectable } from '@nestjs/common';
import { Page } from '../common/pagination.dto';
import { Many2one, OdooClient, m2oId, m2oName } from '../odoo/odoo.client';
import { ListProductsDto } from './dto/list-products.dto';

interface Product {
  id: number;
  name: string;
  default_code: string | false;
  lst_price: number;
  uom_id: Many2one;
  product_tmpl_id: Many2one;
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

export interface CatalogProduct {
  id: number;
  code: string | null;
  name: string;
  uom: string | null;
  listPrice: number;
  /** Giá sỉ theo bảng giá của khách (dòng giá cố định), từ số lượng tối thiểu. Giá cuối cùng do Odoo tính. */
  tiers: { minQuantity: number; price: number }[];
}

@Injectable()
export class CatalogService {
  constructor(private readonly odoo: OdooClient) {}

  async list(partnerId: number, q: ListProductsDto): Promise<Page<CatalogProduct>> {
    const domain: unknown[] = [['sale_ok', '=', true]];
    const tim = q.q?.trim();
    if (tim) domain.push('|', ['name', 'ilike', tim], ['default_code', 'ilike', tim]);
    const [products, total] = await Promise.all([
      this.odoo.searchRead<Product>('product.product', domain, ['name', 'default_code', 'lst_price', 'uom_id', 'product_tmpl_id'], {
        limit: q.limit,
        offset: q.offset,
        order: 'default_code, name, id',
      }),
      this.odoo.searchCount('product.product', domain),
    ]);
    const tiers = await this.tiers(partnerId, products);
    return {
      items: products.map((p) => ({
        id: p.id,
        code: p.default_code || null,
        name: p.name,
        uom: m2oName(p.uom_id),
        listPrice: p.lst_price,
        tiers: tiers.get(p.id) ?? [],
      })),
      total,
      page: q.page,
      limit: q.limit,
    };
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
