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
