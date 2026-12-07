import { Money } from '../components/ui';
import { fmtNumber, fmtUom } from '../lib/format';
import type { CartLine } from './context';
import { type CartSums, unitPrice } from './pricing';

/** Khối tạm tính tối; saved > 0 thì thêm dòng "đã giảm nhờ giá sỉ" (giỏ gọn). */
export function Totals({ total, saved = 0 }: { total: number; saved?: number }) {
  return (
    <div className="total-box">
      <span className="label">
        Tạm tính<small>chưa gồm thuế</small>
      </span>
      <Money value={total} strong />
      {saved > 0 && (
        <span className="saved">
          Đã giảm <Money value={saved} /> nhờ giá sỉ
        </span>
      )}
    </div>
  );
}

/** Giá niêm yết, phần giảm theo mốc số lượng (khi có) rồi khối tạm tính: ngăn kéo giỏ và khung gửi đơn. */
export function PriceSummary({ sums, small }: { sums: CartSums; small?: boolean }) {
  return (
    <>
      {sums.saved > 0 && (
        <dl className={small ? 'kv small' : 'kv'}>
          <div>
            <dt>Theo giá niêm yết</dt>
            <dd>
              <Money value={sums.list} />
            </dd>
          </div>
          <div>
            <dt>Giảm theo mốc số lượng</dt>
            <dd className="positive">
              − <Money value={sums.saved} />
            </dd>
          </div>
        </dl>
      )}
      <Totals total={sums.total} />
    </>
  );
}

/** Gợi ý bậc giá: đã đạt bậc nào (tiết kiệm bao nhiêu) hoặc còn thiếu bao nhiêu để lên bậc kế tiếp. */
export function TierTip({ line }: { line: CartLine }) {
  const p = line.product;
  const unit = fmtUom(p.uom);
  const next = p.tiers.find((t) => t.minQuantity > line.quantity);
  if (next) {
    return (
      <p className="tier-tip">
        Thêm {fmtNumber(next.minQuantity - line.quantity)} {unit} (đủ {fmtNumber(next.minQuantity)}) để được giá{' '}
        <Money value={next.price} />/{unit}
      </p>
    );
  }
  const price = unitPrice(p, line.quantity);
  if (price < p.listPrice) {
    return (
      <p className="tier-tip ok">
        Đã đạt giá sỉ, tiết kiệm <Money value={(p.listPrice - price) * line.quantity} />
      </p>
    );
  }
  return null;
}
