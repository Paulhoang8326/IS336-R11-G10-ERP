import { Body, Controller, Get, Param, ParseIntPipe, Post, Query } from '@nestjs/common';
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

  @Post()
  create(@CurrentPartner() partnerId: number, @Body() dto: CreateOrderDto): Promise<OrderDetail> {
    return this.orders.create(partnerId, dto);
  }
}
