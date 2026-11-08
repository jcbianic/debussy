// Les pages d'une liste, sans Vue ni Nuxt : où commence et finit la page, combien il y en a, quels numéros montrer. Commun à toutes les
// briques (chacune pagine ses listes de la même façon). Testé par `pnpm test`.

/** La page `page` (bornée) d'une liste de `total` éléments, `size` par page : son décalage, ses bornes « de … à … » (1-based). */
export function pageBounds(total: number, page: number, size: number) {
  const pages = Math.max(1, Math.ceil(total / size));
  const current = Math.min(Math.max(1, Math.trunc(page) || 1), pages);
  const offset = (current - 1) * size;
  return { page: current, pages, offset, from: total ? offset + 1 : 0, to: Math.min(offset + size, total) };
}

/** Les numéros de page à montrer : la première, la dernière, la page courante et ses voisines ; un trou devient « … ». */
export function pageWindow(page: number, pages: number): (number | "…")[] {
  const out: (number | "…")[] = [];
  for (let p = 1; p <= pages; p++) {
    if (p === 1 || p === pages || Math.abs(p - page) <= 1) out.push(p);
    else if (out[out.length - 1] !== "…") out.push("…");
  }
  return out;
}
