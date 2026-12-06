import { IsIn, IsOptional } from 'class-validator';
import { PaginationDto } from '../../common/pagination.dto';

export class ListInvoicesDto extends PaginationDto {
  /** unpaid: chỉ hóa đơn còn nợ, sắp theo hạn thanh toán. */
  @IsOptional()
  @IsIn(['all', 'unpaid'])
  status: 'all' | 'unpaid' = 'all';
}
