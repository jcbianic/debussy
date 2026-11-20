// The Observabilité page: what Debussy watches, a tab per brick that has something to show (the machine, the account…). The shell names
// none of them: a page of a layer under /observability/ declares itself a tab (`definePageMeta({ observability: { label, order } })`),
// and the shell reads the tabs from the router. Without Vue or Nuxt; tested by `pnpm test`.
import type { Tongue } from "./format.ts";
import type { MessageKey } from "./i18n.ts";

/** What a page declares to be a tab of the Observabilité page: its label (a message key, `tk("…")`), and its place (the lower first; then by label); `command` and
 * `keys`: the id of the command that goes to it when it is not its address, and its shortcut (the Sessions keep `go.sessions`, `g s`). */
export interface ObservabilityTab { label: MessageKey; order?: number; command?: string; keys?: readonly string[] }

/** The sidebar's entry of the Observabilité page: the shell's own, not a brick's. */
export const OBSERVABILITY_NAV = { id: "observability", to: "/observability", match: "/observability", icon: "i-lucide-activity", keys: ["g o"] };

/** The tabs, from the routes that declare one, in their order. */
export function observabilityTabs(routes: readonly { path: string; meta: { observability?: ObservabilityTab } }[], { language, label: say }: Tongue): { to: string; label: string; command?: string; keys?: readonly string[] }[] {
  return routes
    .flatMap((r) => (r.meta.observability ? [{ to: r.path, ...r.meta.observability, label: say(r.meta.observability.label) }] : []))
    .sort((a, b) => (a.order ?? 0) - (b.order ?? 0) || a.label.localeCompare(b.label, language))
    .map(({ to, label, command, keys }) => ({ to, label, command, keys }));
}

/** The counts the tabs wear, given by message key (what a tab declares) and worn by label (what `BaseTabs` looks up), in the reader's language. */
export const countsByLabel = <N>(counts: Readonly<Record<string, N>>, { label }: Tongue): Record<string, N> =>
  Object.fromEntries(Object.entries(counts).map(([key, n]) => [label(key as MessageKey), n]));
