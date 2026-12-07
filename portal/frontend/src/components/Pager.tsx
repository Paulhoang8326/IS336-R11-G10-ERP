export function Pager({
  page,
  limit,
  total,
  noun,
  onPage,
}: {
  page: number;
  limit: number;
  total: number;
  noun: string;
  onPage: (p: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / limit));
  const from = total ? (page - 1) * limit + 1 : 0;
  const to = Math.min(total, page * limit);
  return (
    <nav className="pager" aria-label="Phân trang">
      <span className="muted num">
        {from}–{to} trong {total} {noun}
      </span>
      {pages > 1 && (
        <span className="pager-buttons">
          <button type="button" className="btn secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>
            Trước
          </button>
          <button type="button" className="btn secondary" disabled={page >= pages} onClick={() => onPage(page + 1)}>
            Sau
          </button>
        </span>
      )}
    </nav>
  );
}
