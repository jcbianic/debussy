// What a board delivered, without Vue or Nuxt: the clusters of its Delivered tab as tiles, in the order the domain gave them (`Cards.delivered`, ADR 0111),
// each with its name, its count, its cards and its tint. The console rules nothing here: it places what the brick computed. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { dayOf, type Tongue } from "../../../../app/utils/format.ts";
import { tk } from "../../../../app/utils/i18n.ts";

/** What the brick said, and once the release lens was read (`withReleases`) the tags it knows, oldest first (`release_tags`: absent while none was read). */
export type BoardDelivered = Omit<Schemas["BoardDelivered"], "cards"> & { cards: DeliveredCard[]; release_tags?: string[] };
/** A delivered card, and its release when the lens was read: a tag, `unreleased` (merged, no tag yet) or `none` (no merged pull request). */
export type DeliveredCard = Schemas["BoardDelivered"]["cards"][number] & { release?: string };
export type BoardReleases = Schemas["BoardReleases"];

/** The skin's tints (`--sk-tint-*`), given to the named themes in the order they come; the ninth and the cards with no theme stay neutral (`""`). */
export const DELIVERED_TINTS = ["red", "orange", "yellow", "green", "teal", "blue", "violet", "pink"] as const;

export interface DeliveredTile { theme: string; name: string; count: number; tint: string; cards: DeliveredCard[] }

/** The tiles of a board's delivered: one per cluster, the largest first, « Sans thème » last, as the brick ordered them. */
export function deliveredTiles(view: BoardDelivered, { t }: Tongue): DeliveredTile[] {
  let named = 0;
  return view.themes.map(({ theme, cards }) => ({
    theme,
    name: theme || t("board.delivered.noTheme"),
    count: cards,
    tint: theme ? (DELIVERED_TINTS[named++] ?? "") : "",
    cards: view.cards.filter((c) => c.theme === theme),
  }));
}

/** The two drawings of the same delivered: the network (the main one, wide screens) or the islands (the phone's). It lives in the URL (`?shape=`). */
export type DeliveredShape = "network" | "islands";
/** Under this width (px) the islands are the default shape. */
export const DELIVERED_NARROW = 760;
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

/** The shape the URL asks for; without a valid one, the network, or the islands on a narrow screen. */
export function deliveredShape(query: RouteQuery, narrow: boolean): DeliveredShape {
  const v = Array.isArray(query.shape) ? query.shape[0] : query.shape;
  return v === "network" || v === "islands" ? v : narrow ? "islands" : "network";
}

/** What goes into the URL for a shape: nothing when it is the one the screen gives anyway, so that the address stays plain. */
export const deliveredShapeQuery = (shape: DeliveredShape, narrow: boolean): Record<string, string> => (shape === (narrow ? "islands" : "network") ? {} : { shape });

// ── Shared filters (T2c): theme, delivery period, type, mother's state. Choices of one filter are OR, the filters AND. All of it lives in the URL. ──
export type MotherState = "none" | "delivered" | "open" | "closed";
const MOTHERS: readonly MotherState[] = ["none", "delivered", "open", "closed"];
const MOTHER_LABELS = { none: tk("board.delivered.mother.none"), delivered: tk("board.delivered.mother.delivered"), open: tk("board.delivered.mother.open"), closed: tk("board.delivered.mother.closed") } as const;
export interface DeliveredFilter { themes: string[]; from: string; to: string; types: string[]; parents: MotherState[]; releases: string[] }
export type DeliveredFilterKey = "theme" | "type" | "parent" | "release";

const list = (v: unknown) => (typeof v === "string" ? v.split(",").filter(Boolean) : []);
const day = (v: unknown) => (typeof v === "string" && /^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/.test(v) ? v : "");

/** The filter an URL query says; what it does not know is ignored, and a range typed backwards is put in order. */
export function deliveredFilter(query: Record<string, unknown>): DeliveredFilter {
  let [from, to] = [day(query.from), day(query.to)];
  if (from && to && from > to) [from, to] = [to, from];
  return { themes: list(query.theme), from, to, types: list(query.type), parents: list(query.parent).filter((p): p is MotherState => MOTHERS.includes(p as MotherState)), releases: list(query.release) };
}

/** The URL parameters of a filter: only the ones set (none for no filter). */
export function deliveredQuery(f: DeliveredFilter): Record<string, string> {
  return {
    ...(f.themes.length ? { theme: f.themes.join(",") } : {}), ...(f.from ? { from: f.from } : {}), ...(f.to ? { to: f.to } : {}),
    ...(f.types.length ? { type: f.types.join(",") } : {}), ...(f.parents.length ? { parent: f.parents.join(",") } : {}), ...(f.releases.length ? { release: f.releases.join(",") } : {}),
  };
}

export const deliveredFiltered = (f: DeliveredFilter) => Object.keys(deliveredQuery(f)).length > 0;

/** The state of a card's mother, from what the brick said: none, delivered (among the cards), else its outcome (`""` open, `failure` closed). */
function motherOf(c: DeliveredCard, view: BoardDelivered): MotherState {
  if (!c.parent) return "none";
  if (view.cards.some((x) => x.id === c.parent)) return "delivered";
  return view.parents.find((p) => p.id === c.parent)?.outcome === "failure" ? "closed" : "open";
}

/** Whether a card passes the filter, `except` set aside (to count an option of that filter). The delivery day is the reader's (`zone`). */
export function passes(c: DeliveredCard, view: BoardDelivered, f: DeliveredFilter, zone: string, except?: DeliveredFilterKey | "period"): boolean {
  if (except !== "theme" && f.themes.length && !f.themes.includes(c.theme)) return false;
  if (except !== "type" && f.types.length && !f.types.includes(c.type)) return false;
  if (except !== "release" && f.releases.length && c.release !== undefined && !f.releases.includes(c.release)) return false;   // a card with no release read is not judged by it
  if (except !== "parent" && f.parents.length && !f.parents.includes(motherOf(c, view))) return false;
  if (except !== "period" && (f.from || f.to)) {
    const d = dayOf(c.delivered_at, zone);
    if ((f.from && d < f.from) || (f.to && d > f.to)) return false;
  }
  return true;
}

/** The cards an option would give: those passing the other filters and that option. */
export function counts(view: BoardDelivered, f: DeliveredFilter, key: DeliveredFilterKey, option: string, zone: string): number {
  return view.cards.filter((c) => passes(c, view, f, zone, key) && (key === "theme" ? c.theme === option : key === "type" ? c.type === option : key === "release" ? c.release === option : motherOf(c, view) === option)).length;
}

/** The delivery days with their number of cards (those passing the other filters), oldest first: the histogram of the period. */
export function deliveredDays(view: BoardDelivered, zone: string, f?: DeliveredFilter): [string, number][] {
  const by = new Map<string, number>();
  for (const c of view.cards) if (!f || passes(c, view, f, zone, "period")) { const d = dayOf(c.delivered_at, zone); if (d) by.set(d, (by.get(d) ?? 0) + 1); }
  return [...by].sort((a, b) => (a[0] < b[0] ? -1 : 1));
}

/** The view narrowed to the cards that pass the filter: the clusters keep the domain's order and lose their empty ones, `total` follows. */
export function narrowDelivered(view: BoardDelivered, f: DeliveredFilter, zone: string): BoardDelivered {
  if (!deliveredFiltered(f)) return view;
  const cards = view.cards.filter((c) => passes(c, view, f, zone));
  const n = (theme: string) => cards.filter((c) => c.theme === theme).length;
  return { ...view, total: cards.length, cards, themes: view.themes.map((t) => ({ theme: t.theme, cards: n(t.theme) })).filter((t) => t.cards) };
}

export interface DeliveredOption { value: string; label: string; count: number }
export interface DeliveredOptions { theme: DeliveredOption[]; type: DeliveredOption[]; parent: DeliveredOption[]; release: DeliveredOption[] }

/** The options of each filter, each with the number of cards it would give (the other filters kept). Themes keep the domain's order, types come by first card, mothers in their fixed order. */
export function deliveredOptions(view: BoardDelivered, f: DeliveredFilter, zone: string, { t, label }: Tongue): DeliveredOptions {
  const opt = (key: DeliveredFilterKey, value: string, label: string): DeliveredOption => ({ value, label, count: counts(view, f, key, value, zone) });
  const types = new Map<string, string>();
  for (const c of view.cards) if (!types.has(c.type)) types.set(c.type, c.type_label);
  return {
    theme: view.themes.map((x) => opt("theme", x.theme, x.theme || t("board.delivered.noTheme"))),
    type: [...types].map(([v, label]) => opt("type", v, label)),
    parent: MOTHERS.map((m) => opt("parent", m, label(MOTHER_LABELS[m]))),
    release: view.release_tags ? [...view.release_tags.map((r) => opt("release", r, r)), opt("release", "unreleased", t("board.delivered.release.unreleased")), opt("release", "none", t("board.delivered.release.none"))] : [],
  };
}


// ── The release lens (T4): read outside the ledger, on demand; the view stays whole without it ──

/** The view with the release of each card, from a reading of the board's releases: a card the reading does not know, or an empty one, is `none`. A reading missing or not answered leaves the view as it was. */
export function withReleases(view: BoardDelivered, read: BoardReleases | null | undefined): BoardDelivered {
  if (!read?.answered) return view;
  return { ...view, release_tags: read.tags, cards: view.cards.map((c) => ({ ...c, release: read.cards[c.id] || "none" })) };
}

/** The columns of the release axis: the tags oldest first, « pas encore publiée », « sans release », and the release of each card; none while the lens was not read. */
export function releaseAxis(view: BoardDelivered): { columns: string[]; of: Record<number, string> } | undefined {
  if (!view.release_tags) return undefined;
  return { columns: [...view.release_tags, "unreleased", "none"], of: Object.fromEntries(view.cards.map((c) => [c.id, c.release ?? "none"])) };
}

/** Whether the address asks for the release axis of the network (`?axis=release`). */
export function deliveredAxis(query: Record<string, string | (string | null)[] | null | undefined>): boolean {
  return (Array.isArray(query.axis) ? query.axis[0] : query.axis) === "release";
}

/** What goes into the address for the axis: nothing when it is off. */
export const deliveredAxisQuery = (on: boolean): Record<string, string> => (on ? { axis: "release" } : {});

/** What the release lens is in: `closed` (not wanted, so not read), `reading`, `unanswered` (GitHub or the clone did not say: the view stays whole) or `ready`. */
export function deliveredLens({ wanted, reading, failure, read }: { wanted: boolean; reading: boolean; failure: string; read: BoardReleases | null }): "closed" | "reading" | "unanswered" | "ready" {
  if (!wanted) return "closed";
  if (failure || (read && !read.answered)) return "unanswered";
  return reading || !read ? "reading" : "ready";
}
