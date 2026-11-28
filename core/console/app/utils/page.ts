// The pages of a list, without Vue or Nuxt: where the page starts and ends, how many there are, which numbers to show. Shared by every
// brick (each pages its lists the same way). Tested by `pnpm test`.

/** The page `page` (kept in range) of a list of `total` items, `size` per page: its offset, its bounds « from … to … » (1-based). */
export function pageBounds(total: number, page: number, size: number) {
  const pages = Math.max(1, Math.ceil(total / size));
  const current = Math.min(Math.max(1, Math.trunc(page) || 1), pages);
  const offset = (current - 1) * size;
  return { page: current, pages, offset, from: total ? offset + 1 : 0, to: Math.min(offset + size, total) };
}

/** The page numbers to show: the first, the last, the current page and its neighbours; a gap becomes « … ». */
export function pageWindow(page: number, pages: number): (number | "…")[] {
  const out: (number | "…")[] = [];
  for (let p = 1; p <= pages; p++) {
    if (p === 1 || p === pages || Math.abs(p - page) <= 1) out.push(p);
    else if (out[out.length - 1] !== "…") out.push("…");
  }
  return out;
}

/** The page sizes a list offers, and the default one. */
export const PAGE_SIZES = [25, 50, 100] as const;
export const PAGE_SIZE = 50;

type Query = Record<string, string | null | (string | null)[] | undefined>;
const first = (v: Query[string]) => (Array.isArray(v) ? v[0] : v) ?? "";

/** The page and size a route's query asks for, under `prefix`: a page that is not an integer ≥ 1 is 1, a size out of the list is 50. */
export function pageParams(query: Query, prefix = ""): { page: number; size: number } {
  const page = Number(first(query[`${prefix}page`]));
  const size = Number(first(query[`${prefix}size`]));
  return {
    page: Number.isInteger(page) && page >= 1 ? page : 1,
    size: (PAGE_SIZES as readonly number[]).includes(size) ? size : PAGE_SIZE,
  };
}

/** `query` with `<prefix>page` and `<prefix>size` set to `at`; the defaults (page 1, size 50) are left out, the other keys kept. */
export function withPageParams(query: Query, at: { page: number; size: number }, prefix = ""): Query {
  const { [`${prefix}page`]: _page, [`${prefix}size`]: _size, ...out } = query;
  if (at.page !== 1) out[`${prefix}page`] = String(at.page);
  if (at.size !== PAGE_SIZE) out[`${prefix}size`] = String(at.size);
  return out;
}
