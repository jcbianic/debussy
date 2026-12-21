import type { Tongue } from "./format.ts";
import type { MessageKey } from "./i18n.ts";

export interface LibraryKindMeta { label: MessageKey; order?: number; apart?: true; kinds?: Readonly<Record<string, MessageKey>> }

export type KindCounts = Readonly<Record<string, (n: number) => string>>;

export interface LibraryKindLink { to: string; label: string; kinds: KindCounts; apart?: true }

export function libraryKindLinks(routes: readonly { path: string; meta: { library?: LibraryKindMeta } }[], { language, label: say }: Tongue): LibraryKindLink[] {
  return routes
    .flatMap(({ path, meta: { library: kind } }) => (kind ? [{ to: path, order: kind.order ?? 0, label: say(kind.label), counted: kind.kinds ?? {}, apart: kind.apart }] : []))
    .sort((a, b) => a.order - b.order || a.label.localeCompare(b.label, language))
    .map(({ to, label, counted, apart }) => ({ to, label, apart, kinds: Object.fromEntries(Object.entries(counted).map(([kind, key]) => [kind, (n: number) => say(key, { n })])) }));
}
