// The kinds of the page Library that a layer brings: a page under /library/ declares itself a kind (`definePageMeta({ library: { label, order } })`),
// and the Library's selector reads them from the router, as a link each, naming no brick. Without Vue or Nuxt; tested by `pnpm test`.
import type { Tongue } from "./format.ts";
import type { MessageKey } from "./i18n.ts";

/** What a page declares to be a kind of the Library: its label (a message key, `tk("…")`), and its place (the lower first; then by label). */
export interface LibraryKindMeta { label: MessageKey; order?: number }

/** The kinds the routes declare, as links of the selector, in their order. */
export function libraryKindLinks(routes: readonly { path: string; meta: { library?: LibraryKindMeta } }[], { language, label: say }: Tongue): { to: string; label: string }[] {
  return routes
    .flatMap((r) => (r.meta.library ? [{ to: r.path, order: r.meta.library.order ?? 0, label: say(r.meta.library.label) }] : []))
    .sort((a, b) => a.order - b.order || a.label.localeCompare(b.label, language))
    .map(({ to, label }) => ({ to, label }));
}
