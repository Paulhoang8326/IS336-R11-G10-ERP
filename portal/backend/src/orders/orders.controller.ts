import { Body, Controller, Get, HttpCode, Param, ParseIntPipe, Post, Put, Query } from '@nestjs/common';
import { CurrentPartner } from '../auth/current-partner.decorator';
import { Page, PaginationDto } from '../common/pagination.dto';
import { CreateOrderDto } from './dto/create-order.dto';
import { OrderDetail, OrderSummary, OrdersService } from './orders.service';

@Controller('orders')
export class OrdersController {
  constructor(private readonly orders: OrdersService) {}

  @Get()
  list(@CurrentPartner() partnerId: number, @Query() q: PaginationDto): Promise<Page<OrderSummary>> {
    return this.orders.list(partnerId, q);
  }

  /** Giờ chốt đơn và ngày giao của đơn đặt bây giờ. Khai báo trước ':id'. */
  @Get('delivery-window')
  window() {
    return this.orders.deliveryWindow();
  }

  @Get(':id')
  get(@CurrentPartner() partnerId: number, @Param('id', ParseIntPipe) id: number): Promise<OrderDetail> {
    return this.orders.get(partnerId, id);
  }

  /** Dòng hàng của một đơn cũ (của chính khách) để bỏ lại vào giỏ; hàng không còn bán thì bỏ qua. */
  @Get(':id/reorder')
  reorder(@CurrentPartner() partnerId: number, @Param('id', ParseIntPipe) id: number) {
    return this.orders.reorder(partnerId, id);
  }

  /** Sửa đơn còn chờ duyệt (đơn đặt từ portal, NVKD chưa xử lý): thay toàn bộ dòng hàng. */
  @Put(':id')
  update(@CurrentPartner() partnerId: number, @Param('id', ParseIntPipe) id: number, @Body() dto: CreateOrderDto): Promise<OrderDetail> {
    return this.orders.update(partnerId, id, dto);
  }

  @Post(':id/cancel')
  @HttpCode(200)
  cancel(@CurrentPartner() partnerId: number, @Param('id', ParseIntPipe) id: number): Promise<OrderDetail> {
    return this.orders.cancel(partnerId, id);
  }

  @Post()
  create(@CurrentPartner() partnerId: number, @Body() dto: CreateOrderDto): Promise<OrderDetail> {
    return this.orders.create(partnerId, dto);
  }
}
