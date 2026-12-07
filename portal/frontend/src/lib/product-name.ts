/**
 * Tên hàng trong Odoo gộp cả quy cách: "OVALTINE SOCOLA X2 CANXI 110ML X4 (12 loc/ thung)". Hàm này tách ra
 * tên để đọc ("OVALTINE SOCOLA X2 CANXI") và các thông số để hiện thành nhãn riêng: dung tích hoặc khối lượng
 * ("110 ml"), quy cách lẻ ("Lốc 4") và số lượng mỗi thùng ("12 lốc/thùng"). Tên gốc vẫn giữ nguyên trong dữ liệu;
 * phần nào không nhận ra thì để lại trong tên chứ không đoán.
 */
export interface NameParts {
  title: string;
  size?: string;
  pack?: string;
  perCase?: string;
}

const UNITS: Record<string, string> = {
  chai: 'chai',
  lon: 'lon',
  hop: 'hộp',
  goi: 'gói',
  tuyp: 'tuýp',
  loc: 'lốc',
  binh: 'bình',
  hu: 'hũ',
  bo: 'bộ',
  day: 'dây',
  pet: 'chai',
};

const plain = (s: string) =>
  s
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[đĐ]/g, 'd')
    .toLowerCase()
    .trim();

const unitOf = (raw?: string) => (raw ? UNITS[plain(raw)] : undefined);

function caseText(n: string, unit?: string) {
  return unit ? `${Number(n)} ${unit}/thùng` : `${Number(n)}/thùng`;
}

function sizeText(n: string, unit: string) {
  const u = plain(unit);
  const v = Number(n.replace(',', '.'));
  const f = (x: number) => x.toLocaleString('vi-VN', { maximumFractionDigits: 2 });
  if (u === 'ml') return v >= 1000 ? `${f(v / 1000)} L` : `${f(v)} ml`;
  if (u === 'l') return `${f(v)} L`;
  if (u === 'g' || u === 'gr') return v >= 1000 ? `${f(v / 1000)} kg` : `${f(v)} g`;
  return `${f(v)} kg`;
}

/** Đọc một cụm trong ngoặc hoặc sau gạch nối là số lượng mỗi thùng hay quy cách vỉ; không phải thì trả undefined. */
function readCase(raw: string): Pick<NameParts, 'pack' | 'perCase'> | undefined {
  const t = plain(raw).replace(/\s+/g, ' ');
  let m: RegExpMatchArray | null;
  if ((m = t.match(/^(?:1 )?vi (\d+)(?: vien)?$/))) return { pack: `Vỉ ${m[1]}${t.includes('vien') ? ' viên' : ''}` };
  if ((m = t.match(/^th ?(\d+)$/)) || (m = t.match(/^(\d+)$/))) return { perCase: caseText(m[1]) };
  if ((m = t.match(/^(\d+) ?([a-z]+)? ?\/ ?thung$/))) return { perCase: caseText(m[1], unitOf(m[2])) };
  if ((m = t.match(/^thung ?\/? ?(\d+) ?([a-z]+)?$/))) return { perCase: caseText(m[1], unitOf(m[2])) };
  if ((m = t.match(/^(\d+) ?(chai|lon|hop|goi|tuyp|binh)$/))) return { perCase: caseText(m[1], unitOf(m[2])) };
  return undefined;
}

const cache = new Map<string, NameParts>();

export function splitName(name: string): NameParts {
  const hit = cache.get(name);
  if (hit) return hit;
  const out: NameParts = { title: name };
  let s = ` ${name} `;

  // Mã nhà cung cấp 5 chữ số: " - 24991", "(53998)".
  s = s.replace(/\s*-\s*\d{5}(?=\s)/g, ' ').replace(/\s*\(\d{5}\)/g, ' ');

  // Cụm trong ngoặc là số lượng mỗi thùng hoặc vỉ: "(12 loc/ thung)", "(TH24)", "(24)", "(Vĩ 5)".
  s = s.replace(/\s*-?\s*\(\s*([^()]*?)\s*\)/g, (whole, inner: string) => {
    const r = readCase(inner);
    if (!r) return whole;
    Object.assign(out, r);
    return ' ';
  });
  // Không có ngoặc: "- 30 lon/ Thùng", "108c/thung".
  s = s.replace(/\s*-?\s*x?(\d+)\s*([a-zà-ỹ]+)?\s*\/\s*th[uù]ng\b/i, (_w, n: string, u?: string) => {
    out.perCase ??= caseText(n, unitOf(u));
    return ' ';
  });

  // Nước giải khát: "Lon 320x24 Khay Lốc 6", "Chai nhựa 1500x12".
  s = s.replace(/\s(\d{3,4})x(\d{1,2})(?:\s+(?:khay|tray))?(?:\s+l[oố]c\s+(\d+))?(?:\s+(?:khay|tray))?(?=\s)/i, (_w, ml: string, n: string, loc?: string) => {
    const v = Number(ml);
    out.size = v >= 1000 ? `${(v / 1000).toLocaleString('vi-VN')} L` : `${v} ml`;
    const unit = /\blon\b/i.test(name) ? 'lon' : /chai/i.test(name) ? 'chai' : undefined;
    out.perCase ??= caseText(n, unit);
    if (loc) out.pack = `Lốc ${loc}`;
    return ' ';
  });

  // Dung tích, khối lượng, có khi kèm "x N": "110ML X4", "60ML x34CHAI", "85GX108c", "1KGR17", "BONG1L".
  if (!out.size) {
    s = s.replace(
      /(\d+(?:[.,]\d+)?)\s?(ml|kgr|kg|gr|g|l)\d{0,2}(?:\s?x\s?(\d+)\s?(chai|c|pet|hu|tuyp|bo|day)?)?(?=[\s,(-]|$)/i,
      (_w, n: string, u: string, x?: string, xu?: string) => {
        out.size = sizeText(n, u);
        if (x) {
          // Đã có số lượng mỗi thùng trong ngoặc thì "x4" là lốc 4; chưa có thì "x24" là 24 mỗi thùng.
          if (out.perCase) out.pack = `Lốc ${Number(x)}`;
          else out.perCase = caseText(x, unitOf(xu));
        }
        return ' ';
      },
    );
    // "1KG - 1Kg/Hộp" lặp lại khối lượng.
    if (out.size) s = s.replace(/\s*-?\s*\d+(?:[.,]\d+)?\s?kg\s?\/\s?\S+/i, ' ');
  }

  // Còn "x 100 dây", "x 12" ở cuối tên.
  if (!out.perCase) {
    s = s.replace(/\s+x\s?(\d+)(?:\s?([a-zà-ỹ]+))?\s*$/i, (_w, n: string, u?: string) => {
      out.perCase = caseText(n, unitOf(u));
      return ' ';
    });
  }

  const title = s
    .replace(/\(\s*\)/g, ' ')
    .replace(/\s+/g, ' ')
    .replace(/(\s*-\s*)+$/, '')
    .replace(/^(\s*-\s*)+/, '')
    .replace(/\s-\s(?=-)/g, ' ')
    .trim();
  out.title = title || name;
  cache.set(name, out);
  return out;
}

/** Thông số theo thứ tự hiển thị. */
export function specsOf(p: NameParts): string[] {
  return [p.size, p.pack, p.perCase].filter((x): x is string => !!x);
}
