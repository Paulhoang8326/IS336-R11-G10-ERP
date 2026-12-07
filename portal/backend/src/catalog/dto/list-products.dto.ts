import { Type } from 'class-transformer';
import { IsInt, IsOptional, IsString, MaxLength, Min } from 'class-validator';
import { PaginationDto } from '../../common/pagination.dto';

export class ListProductsDto extends PaginationDto {
  @IsOptional()
  @IsString()
  @MaxLength(100)
  q?: string;

  /** Lọc theo danh mục (gồm danh mục con). */
  @IsOptional()
  @Type(() => Number)
  @IsInt()
  @Min(1)
  category?: number;
}
