import { Controller, Get, Param, ParseIntPipe, Query, StreamableFile } from '@nestjs/common';
import { CurrentPartner } from '../auth/current-partner.decorator';
import { Page } from '../common/pagination.dto';
import { ListInvoicesDto } from './dto/list-invoices.dto';
import { DebtSummary, Invoice, InvoicesService } from './invoices.service';

@Controller()
export class InvoicesController {
  constructor(private readonly invoices: InvoicesService) {}

  @Get('invoices')
  list(@CurrentPartner() partnerId: number, @Query() q: ListInvoicesDto): Promise<Page<Invoice>> {
    return this.invoices.list(partnerId, q);
  }

  @Get('debt-summary')
  debtSummary(@CurrentPartner() partnerId: number): Promise<DebtSummary> {
    return this.invoices.debtSummary(partnerId);
  }

  @Get('invoices/:id/pdf')
  async pdf(@CurrentPartner() partnerId: number, @Param('id', ParseIntPipe) id: number): Promise<StreamableFile> {
    const { filename, content } = await this.invoices.pdf(partnerId, id);
    return new StreamableFile(content, {
      type: 'application/pdf',
      disposition: `attachment; filename="${filename}"`,
      length: content.length,
    });
  }
}
