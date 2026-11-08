// Mise en forme commune à toutes les briques, sans Vue ni Nuxt. Testé par `pnpm test`.

/** Les 8 premiers caractères d'un identifiant : de quoi le reconnaître, et l'adresser (4 suffisent à la CLI). */
export const shortId = (id: string) => id.slice(0, 8);

/** « 2026-11-08T15:00:04Z » → « 08/11 15:00 » (UTC, comme le registre). */
export function shortTime(iso: string | null | undefined): string {
  const m = /^\d{4}-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(iso ?? "");
  return m ? `${m[2]}/${m[1]} ${m[3]}:${m[4]}` : "—";
}

/** Un montant en dollars, deux décimales. */
export const usd = (n: number) => `$${n.toFixed(2)}`;

/** Le temps entre deux horodatages du registre : « 45 s », « 3 min 36 s », « 2 h 54 » ; sans fin, jusqu'à `now`. */
export function duration(start: string, end: string | null, now: number = Date.now()): string {
  const from = Date.parse(start);
  const to = end === null ? now : Date.parse(end);
  if (Number.isNaN(from) || Number.isNaN(to)) return "—";
  const s = Math.max(0, Math.round((to - from) / 1000));
  if (s < 60) return `${s} s`;
  if (s < 3600) return `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`;
  return `${Math.floor(s / 3600)} h ${String(Math.floor((s % 3600) / 60)).padStart(2, "0")}`;
}

/** Un nombre de jetons, court : « 950 », « 118.4k », « 1.0M ». */
export const tokens = (n: number) => (n < 1000 ? String(n) : n < 1_000_000 ? `${(n / 1000).toFixed(1)}k` : `${(n / 1_000_000).toFixed(1)}M`);
