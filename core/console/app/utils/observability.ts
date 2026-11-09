// The Observabilité page: what Debussy watches, a tab per brick that has something to show (the machine, the account…). The shell names
// none of them: a page of a layer under /observability/ declares itself a tab (`definePageMeta({ observability: { label, order } })`),
// and the shell reads the tabs from the router. Without Vue or Nuxt; tested by `pnpm test`.

/** What a page declares to be a tab of the Observabilité page: its label, and its place (the lower first; then by label). */
export interface ObservabilityTab { label: string; order?: number }

/** The sidebar's entry of the Observabilité page: the shell's own, not a brick's. */
export const OBSERVABILITY_NAV = { id: "observability", to: "/observability", match: "/observability", label: "Observabilité", icon: "i-lucide-activity", keys: ["g o"] };

/** The tabs, from the routes that declare one, in their order. */
export function observabilityTabs(routes: readonly { path: string; meta: { observability?: ObservabilityTab } }[]): { to: string; label: string }[] {
  return routes
    .flatMap((r) => (r.meta.observability ? [{ to: r.path, ...r.meta.observability }] : []))
    .sort((a, b) => (a.order ?? 0) - (b.order ?? 0) || a.label.localeCompare(b.label, "fr"))
    .map(({ to, label }) => ({ to, label }));
}
