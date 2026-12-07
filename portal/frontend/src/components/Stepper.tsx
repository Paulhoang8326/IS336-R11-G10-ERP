import { useState } from 'react';

/**
 * Số lượng trong giỏ: 0 thì hiện nút "Thêm" (đặt `start`), có hàng thì − ô số +.
 * Gõ số rồi rời ô (hoặc Enter) mới ghi vào giỏ; 0 là bỏ khỏi giỏ.
 */
export function Stepper({
  value,
  start = 1,
  label,
  addLabel = 'Thêm',
  small,
  onChange,
}: {
  value: number;
  start?: number;
  label: string;
  /** Chữ trên nút khi chưa có trong giỏ, vd "Thêm 24". */
  addLabel?: string;
  /** Bản nhỏ cho giỏ gọn bên phải. */
  small?: boolean;
  onChange: (n: number) => void;
}) {
  const [text, setText] = useState(String(value));
  // Giỏ đổi từ nơi khác (nút −/+, xóa): cập nhật ô số theo giá trị mới.
  const [seen, setSeen] = useState(value);
  if (seen !== value) {
    setSeen(value);
    setText(String(value));
  }

  if (!value) {
    return (
      <button type="button" className="btn secondary add-btn" onClick={() => onChange(start)} aria-label={`Thêm ${start} ${label}`}>
        {addLabel}
      </button>
    );
  }

  const commit = () => {
    const n = Number(text.replace(',', '.'));
    if (Number.isFinite(n) && n >= 0) onChange(Math.round(n * 1000) / 1000);
    else setText(String(value));
  };

  return (
    <span className={small ? 'stepper small' : 'stepper'}>
      <button type="button" onClick={() => onChange(Math.max(0, value - 1))} aria-label={`Bớt 1 ${label}`}>
        −
      </button>
      <input
        type="text"
        inputMode="decimal"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => {
          if (e.key === 'Enter') (e.target as HTMLInputElement).blur();
        }}
        aria-label={`Số lượng ${label}`}
      />
      <button type="button" onClick={() => onChange(value + 1)} aria-label={`Thêm 1 ${label}`}>
        +
      </button>
    </span>
  );
}
