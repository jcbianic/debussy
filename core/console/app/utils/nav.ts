import type { Tongue } from "./format.ts";
import type { MessageKey } from "./i18n.ts";

export interface NavItem { id: string; to: string; label: string; icon: string; image?: string; tint?: string; hint?: string; framed?: boolean; room?: boolean; badge?: number; badgeLabel?: string; badgeTone?: "warn"; tag?: string; match: string; pipeline?: PipelineSegment[]; keys?: readonly string[]; command?: string; paused?: boolean; heading?: string; divider?: boolean }

export interface NavSection { id: string; label?: string; items: NavItem[] }

export const HOME_NAV: NavItem = { id: "home", to: "/", match: "/", label: "Accueil", icon: "i-lucide-house", command: "go.home", keys: ["g h"] };

export function homeEntry(hand: number | null, { t }: Tongue): NavItem {
  const label = t("shell.home.title");
  return hand ? { ...HOME_NAV, label, badge: hand, badgeTone: "warn", badgeLabel: t("shell.home.total", { n: hand }) } : { ...HOME_NAV, label };
}

export interface ExtensionNavSpec { extension: string; to: string; label: MessageKey; icon: string; keys?: string[]; settings?: string }

/** An address of the console: it starts with a slash, and not with two (`//host` leaves it). */
const inConsole = (to: string): boolean => to.startsWith("/") && !to.startsWith("//");

export function extensionEntries(specs: readonly ExtensionNavSpec[], extensions: readonly { name: string; state: string }[] | undefined, { label }: Tongue): NavItem[] {
  const loaded = new Set((extensions ?? []).filter((e) => e.state === "loaded").map((e) => e.name));
  return specs
    .filter((s) => loaded.has(s.extension) && inConsole(s.to) && (s.settings === undefined || inConsole(s.settings)))
    .map((s) => ({ id: `extension-${s.extension}`, to: s.to, match: s.to, label: label(s.label), icon: s.icon, ...(s.keys ? { keys: s.keys } : {}) }));
}

export const navItems = (sections: readonly NavSection[]): NavItem[] => sections.flatMap((s) => s.items);

export interface PipelineSegment { id: string; label: string; n: number; progress: number }

export interface Brand { name: string; logo: string | null; by: string }

/** A `label` with a `param` says the value inside its own text (« Carte n° 5 »), under the name `n`. */
export type CrumbSpec = { label: MessageKey; param?: string; to?: string } | { param: string; to?: string; verbatim?: true };
export interface Crumb { label: string; to?: string; home?: true; verbatim?: true }

type Params = Record<string, string | string[] | undefined>;

export function resolveCrumbs(specs: readonly CrumbSpec[] | undefined, params: Params, names: Readonly<Record<string, string>>, { label: say }: Tongue): Crumb[] {
  const value = (name: string) => [params[name] ?? ""].flat().join("/");
  return (specs ?? []).map((s) => {
    const label = "label" in s ? say(s.label, s.param ? { n: value(s.param) } : undefined) : (names[value(s.param)] ?? value(s.param));
    const verbatim = "verbatim" in s && s.verbatim ? { verbatim: true as const } : {};   // a name (a skill's) keeps its case
    return s.to ? { label, ...verbatim, to: s.to.replace(/\[(\w+)\]/g, (_, name: string) => encodeURIComponent(value(name))) } : { label, ...verbatim };
  });
}

export function shapeCrumbs(crumbs: readonly Crumb[], { t }: Tongue): Crumb[] {
  const home = t("shell.home.title");
  const cap = (c: Crumb): Crumb => c.verbatim ? c : ({ ...c, label: c.label.charAt(0).toLocaleUpperCase() + c.label.slice(1) });
  if (!crumbs.length || (crumbs.length === 1 && !crumbs[0]!.to && crumbs[0]!.label === home)) return crumbs.map(cap);
  return [{ label: home, to: "/", home: true }, ...crumbs.map(cap)];
}

/** The entry is the current page on its path and below it (at a segment's boundary), not on a mere prefix. The root is the exception,
 * and the rule's, not an entry's option: every path is below it, so it is current on itself alone (the home, not every page). */
export function isCurrent(item: Pick<NavItem, "match">, path: string): boolean {
  return path === item.match || (item.match !== "/" && path.startsWith(`${item.match}/`));
}

export function navPath(path: string, trail: { path: string; crumbs: readonly Crumb[] } | null): string {
  return (trail?.path === path && trail.crumbs.find((c) => c.to)?.to?.split("?")[0]) || path;   // a parent's address may carry its view (`/plan?vue=route`): the entry is matched on the path
}

export function parentPath(crumbs: readonly Crumb[]): string | null {
  return crumbs.slice(0, -1).findLast((c) => c.to)?.to ?? null;
}
