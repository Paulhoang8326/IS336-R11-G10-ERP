import { Controller, Get, Query } from '@nestjs/common';
import { CurrentPartner } from '../auth/current-partner.decorator';
import { Page } from '../common/pagination.dto';
import { CatalogProduct, CatalogService } from './catalog.service';
import { ListProductsDto } from './dto/list-products.dto';

@Controller('products')
export class CatalogController {
  constructor(private readonly catalog: CatalogService) {}

  @Get()
  list(@CurrentPartner() partnerId: number, @Query() q: ListProductsDto): Promise<Page<CatalogProduct>> {
    return this.catalog.list(partnerId, q);
  }
}
