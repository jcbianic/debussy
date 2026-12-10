// The shell's navigation, without Vue or Nuxt: the entry a brick gives the sidebar, and the crumbs a page declares
// (`definePageMeta({ crumbs })`, resolved by the layout). Tested by `pnpm test`.
import type { Tongue } from "./format.ts";
import type { MessageKey } from "./i18n.ts";

/** A brick's entry in the sidebar. `match`: the start of the paths where it is the current page; `image`: an image in place of the
 * icon (the instance's icon), the icon coming back when it does not load; `tint`: a colour of the palette, the icon drawn on a
 * tile of it (a board's look); `tag`: a word on the entry (« dev »), `badge`: a count (`badgeLabel`: what a screen reader hears of it, `badgeTone`: warn when it asks for the Director); `pipeline`: its cards by state, drawn as a bar;
 * `paused`: it is held (a board paused), drawn dimmed and offering to resume; `heading`: a title drawn above it, where a group of entries begins; `divider`: a rule drawn above it instead, between two groups with none; `keys`: the shortcuts that go to it (by default, its brick's; once the keymap resolved, those that act: app/utils/keys.ts); `command`: the id of its
 * command when its address does not make a good one (`go.instance.steward`, for a path with a fragment): read as a `Destination`'s (app/utils/keys.ts). */
export interface NavItem { id: string; to: string; label: string; icon: string; image?: string; tint?: string; hint?: string; badge?: number; badgeLabel?: string; badgeTone?: "warn"; tag?: string; match: string; pipeline?: PipelineSegment[]; keys?: readonly string[]; command?: string; paused?: boolean; heading?: string; divider?: boolean }

/** A group of entries, under a header when it has a label: what the sidebar draws (Boards, Opération; the Accueil's has none, its
 * header would only repeat its one entry). */
export interface NavSection { id: string; label?: string; items: NavItem[] }

/** The home's entry, alone in the first section of the sidebar. The home is the shell's page (app/pages/index.vue), no brick's: its entry
 * lives here, with the shell's navigation. Its command is named, `goId("/")` being `go`, the prefix of every « Aller à » command (a
 * `go = "g h"` key of the instance's `[shortcuts]` could not live beside a `[shortcuts.go]` table, ADR 0031 D5): `go.home`. */
export const HOME_NAV: NavItem = { id: "home", to: "/", match: "/", label: "Accueil", icon: "i-lucide-house", command: "go.home", keys: ["g h"] };

/** The home's entry with what awaits the Director as its badge (warn, said in words to a screen reader), the same figure as the band's hand and the tab's title; none at 0 or while it is not read (null). */
export function homeEntry(hand: number | null, { t }: Tongue): NavItem {
  const label = t("shell.home.title");
  return hand ? { ...HOME_NAV, label, badge: hand, badgeTone: "warn", badgeLabel: t("shell.home.total", { n: hand }) } : { ...HOME_NAV, label };
}

/** What an extension's console layer declares in its app config (`extensionNav`, ADR 0057 D11), one per extension: its entry in the sidebar (`to`: a page of the console, `label`: a key of its catalogue,
 * `keys`: the shortcuts that go to it) and, when it has them, the address of its settings (`settings`: a page of the console, or a place on one; the core knows no field of them). Public from ADR 0057 D11's pinning: its shape holds. */
export interface ExtensionNavSpec { extension: string; to: string; label: MessageKey; icon: string; keys?: string[]; settings?: string }

/** An address of the console: it starts with a slash, and not with two (`//host` leaves it). */
const inConsole = (to: string): boolean => to.startsWith("/") && !to.startsWith("//");

/** The entries the extensions give the sidebar, under the Home: only those of an extension the instance reports `loaded` (a layer whose `wire` failed draws nothing, ADR 0057 D10), and only if their address, and their settings', stay in the console. */
export function extensionEntries(specs: readonly ExtensionNavSpec[], extensions: readonly { name: string; state: string }[] | undefined, { label }: Tongue): NavItem[] {
  const loaded = new Set((extensions ?? []).filter((e) => e.state === "loaded").map((e) => e.name));
  return specs
    .filter((s) => loaded.has(s.extension) && inConsole(s.to) && (s.settings === undefined || inConsole(s.settings)))
    .map((s) => ({ id: `extension-${s.extension}`, to: s.to, match: s.to, label: label(s.label), icon: s.icon, ...(s.keys ? { keys: s.keys } : {}) }));
}

/** Every entry of the sections as one list, in the sidebar's order: what the keymap and the palette go through. */
export const navItems = (sections: readonly NavSection[]): NavItem[] => sections.flatMap((s) => s.items);

/** A segment of an entry's pipeline: a state, its cards (its width), and how far along the flow it is (0 to 100, its colour). */
export interface PipelineSegment { id: string; label: string; n: number; progress: number }

/** The console's brand, at the top of the sidebar: whom it runs for, its logo (null: Debussy's), and the word under the name. */
export interface Brand { name: string; logo: string | null; by: string }

/** A crumb declared by a page: a fixed label (a message key, `tk("…")`: said in the reader's language), or the value of a route parameter (or the name the page gives that value: a session's
 * page is reached by its id, its crumb says its name); its link may name a parameter in brackets (`/boards/[board]`), replaced by its
 * value. */
export type CrumbSpec = { label: MessageKey; to?: string } | { param: string; to?: string; verbatim?: true };
/** A crumb as shown. */
export interface Crumb { label: string; to?: string; home?: true; verbatim?: true }

type Params = Record<string, string | string[] | undefined>;

/** A page's crumbs, the route's parameters replaced by their value, or by the name the page gave that value (`names`). */
export function resolveCrumbs(specs: readonly CrumbSpec[] | undefined, params: Params, names: Readonly<Record<string, string>>, { label: say }: Tongue): Crumb[] {
  const value = (name: string) => [params[name] ?? ""].flat().join("/");
  return (specs ?? []).map((s) => {
    const label = "label" in s ? say(s.label) : (names[value(s.param)] ?? value(s.param));
    const verbatim = "verbatim" in s && s.verbatim ? { verbatim: true as const } : {};   // a name (a skill's) keeps its case
    return s.to ? { label, ...verbatim, to: s.to.replace(/\[(\w+)\]/g, (_, name: string) => encodeURIComponent(value(name))) } : { label, ...verbatim };
  });
}

/** The trail as the header shows it: each step starts with a capital (a board's id, `debussy`, reads `Debussy`; the rest of the word is left as it is) but a `verbatim` one (a skill's name),
 * and every page but the home itself starts from the home (`home`: drawn as an icon, its label said to screen readers). */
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

/** The address the sidebar reads as the current page: the page's own, or, when the page draws its own trail (`trail`, for its path
 * alone), where that trail starts: a card, at its one address `/cards/<n>`, is in its board. */
export function navPath(path: string, trail: { path: string; crumbs: readonly Crumb[] } | null): string {
  return (trail?.path === path && trail.crumbs.find((c) => c.to)?.to) || path;
}

/** Where « up » leads from a page: its nearest crumb above it that is a link; null: the page has none (a board, the sessions). */
export function parentPath(crumbs: readonly Crumb[]): string | null {
  return crumbs.slice(0, -1).findLast((c) => c.to)?.to ?? null;
}
