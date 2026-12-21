import type { Tongue } from "./format.ts";
import type { MessageKey } from "./i18n.ts";

export interface ObservabilityTab { label: MessageKey; order?: number; command?: string; keys?: readonly string[] }

export const OBSERVABILITY_NAV = { id: "observability", to: "/observability", match: "/observability", icon: "i-lucide-activity", keys: ["g o"] };

export function observabilityTabs(routes: readonly { path: string; meta: { observability?: ObservabilityTab } }[], { language, label: say }: Tongue): { to: string; label: string; command?: string; keys?: readonly string[] }[] {
  return routes
    .flatMap((r) => (r.meta.observability ? [{ to: r.path, ...r.meta.observability, label: say(r.meta.observability.label) }] : []))
    .sort((a, b) => (a.order ?? 0) - (b.order ?? 0) || a.label.localeCompare(b.label, language))
    .map(({ to, label, command, keys }) => ({ to, label, command, keys }));
}

export const countsByLabel = <N>(counts: Readonly<Record<string, N>>, { label }: Tongue): Record<string, N> =>
  Object.fromEntries(Object.entries(counts).map(([key, n]) => [label(key as MessageKey), n]));
