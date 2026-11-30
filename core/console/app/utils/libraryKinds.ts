// The kinds of the page Library that a layer brings: a page under /library/ declares itself a kind (`definePageMeta({ library: { label, order,
// kinds } })`), and the Library's selector reads them from the router, an option each beside its own, naming no brick. Without Vue or Nuxt;
// tested by `pnpm test`.
import type { Tongue } from "./format.ts";
import type { MessageKey } from "./i18n.ts";

/** What a page declares to be a kind of the Library: its label (a message key, `tk("…")`), its place (the lower first; then by label), and
 *  `apart`: a view that is no shelf of what the sources offer (Sources, Updates): a rule before its tab, left out of the totals by source; and
 *  the kinds of the sources it counts, each a word of the domain's `offers` and the plural message that counts it (« {n} board | {n} boards »). */
export interface LibraryKindMeta { label: MessageKey; order?: number; apart?: true; kinds?: Readonly<Record<string, MessageKey>> }

/** How each kind of the sources is counted in words, by the word of the domain's `offers`. */
export type KindCounts = Readonly<Record<string, (n: number) => string>>;

/** A kind a page declares, as the selector shows it: its address, its label, and how the kinds it counts are said. */
export interface LibraryKindLink { to: string; label: string; kinds: KindCounts; apart?: true }

/** The kinds the routes declare, as options of the selector, in their order, in the reader's language. */
export function libraryKindLinks(routes: readonly { path: string; meta: { library?: LibraryKindMeta } }[], { language, label: say }: Tongue): LibraryKindLink[] {
  return routes
    .flatMap(({ path, meta: { library: kind } }) => (kind ? [{ to: path, order: kind.order ?? 0, label: say(kind.label), counted: kind.kinds ?? {}, apart: kind.apart }] : []))
    .sort((a, b) => a.order - b.order || a.label.localeCompare(b.label, language))
    .map(({ to, label, counted, apart }) => ({ to, label, apart, kinds: Object.fromEntries(Object.entries(counted).map(([kind, key]) => [kind, (n: number) => say(key, { n })])) }));
}
