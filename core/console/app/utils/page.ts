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
