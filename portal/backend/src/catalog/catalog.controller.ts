import { Controller, Get, Header, Param, ParseIntPipe, Query, StreamableFile } from '@nestjs/common';
import { CurrentPartner } from '../auth/current-partner.decorator';
import { Page } from '../common/pagination.dto';
import { CatalogProduct, CatalogService, Category, FrequentProduct } from './catalog.service';
import { ListProductsDto } from './dto/list-products.dto';

@Controller('products')
export class CatalogController {
  constructor(private readonly catalog: CatalogService) {}

  @Get()
  list(@CurrentPartner() partnerId: number, @Query() q: ListProductsDto): Promise<Page<CatalogProduct>> {
    return this.catalog.list(partnerId, q);
  }

  /** Các route cố định khai báo trước ':id'. */
  @Get('categories')
  categories(): Promise<Category[]> {
    return this.catalog.categories();
  }

  @Get('frequent')
  frequent(@CurrentPartner() partnerId: number): Promise<FrequentProduct[]> {
    return this.catalog.frequent(partnerId);
  }

  /** Ảnh sản phẩm: cần đăng nhập như mọi route khác; trình duyệt giữ cache một ngày. */
  @Get(':id/image')
  @Header('Cache-Control', 'private, max-age=86400')
  async image(@Param('id', ParseIntPipe) id: number): Promise<StreamableFile> {
    const { content, type } = await this.catalog.image(id);
    return new StreamableFile(content, { type, length: content.length });
  }
}
