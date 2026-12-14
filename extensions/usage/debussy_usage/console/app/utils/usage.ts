// What the usage layer counts, pure (ADR 0086): the clicks it keeps, the commands it names, the time the Director is active, the
// context, and the batch it posts. Only words of the code are read: no aria-label, no text, no coordinates, no route parameter.

import type { UsageDraft } from "./usageDrafts.ts";
import type { UsageFigures } from "./usageFigures.ts";

export type UsageRole = "button" | "link" | "tab" | "checkbox" | "radio" | "switch" | "menuitem" | "option" | "field" | "other";
export type UsageEvent =
  | { type: "click"; page: string; el: string | null; up?: string[]; role: UsageRole }
  | { type: "visit"; page: string; active_ms: number; width: "narrow" | "medium" | "wide"; rail: UsageRail; lang: string; depth?: number; blocks?: Record<string, number> }
  | { type: "command"; page: string; id: string; via: "key" | "palette" }
  | UsageDraft;
export type UsageRail = "none" | "open" | "folded" | "squeezed";
export type UsageLimits = { batch_events: number; batch_bytes: number };

const ROLES = new Set(["button", "link", "tab", "checkbox", "radio", "switch", "menuitem", "option"]);
const ROLED = [...ROLES].map((r) => `[role="${r}"]`);
const INTERACTIVE = ["button", "a", "input", "select", "textarea", "summary", '[contenteditable=""]', '[contenteditable="true"]', ...ROLED].join(",");
const BUTTONS = new Set(["button", "submit", "reset", "image"]);
export const MERGE_MS = 300;       // two clicks on one element closer than this are one
export const GAP_MS = 60_000;      // the most a pause between two gestures adds to the active time
export const FLUSH_MS = 30_000;    // a batch that is not empty leaves at the latest after this
export const MAX_UP = 4;           // the named ancestors a click says above its nearest name

/** A route name or any word the server's vocabulary accepts; else `other`. */
export const usageWord = (name: unknown): string => (typeof name === "string" && /^[a-z][a-z0-9-]{0,63}$/.test(name) ? name : "other");

function roleOf(el: Element): UsageRole {
  const given = el.getAttribute("role");
  if (given && ROLES.has(given)) return given as UsageRole;
  const tag = el.tagName.toLowerCase();
  if (tag === "a") return "link";
  if (tag === "button" || tag === "summary") return "button";
  if (tag === "textarea" || tag === "select" || el.hasAttribute("contenteditable")) return "field";
  if (tag === "input") {
    const type = (el.getAttribute("type") ?? "text").toLowerCase();
    return type === "checkbox" || type === "radio" ? type : BUTTONS.has(type) ? "button" : "field";
  }
  return "other";
}

/** The click on `target`: its nearest interactive element's role and the nearest `data-test` (its own or an ancestor's), whatever it
 * says, then those of up to `MAX_UP` ancestors above it (`up`, absent when there is none): the server keeps the nearest one the
 * console's sources hold, so a name built from an id gives way to the literal one around it. A click on nothing interactive gives none. */
export function usageClick(target: EventTarget | null, page: string): Extract<UsageEvent, { type: "click" }> | null {
  const from = target as Element | null;
  const el = typeof from?.closest === "function" ? from.closest(INTERACTIVE) : null;
  if (!el) return null;
  const named: string[] = [];
  for (let at = el.closest("[data-test]"); at && named.length <= MAX_UP; at = at.parentElement?.closest("[data-test]") ?? null) named.push(at.getAttribute("data-test") ?? "");
  const [nearest, ...up] = named;
  return { type: "click", page, el: nearest ?? null, ...(up.length ? { up } : {}), role: roleOf(el) };
}

/** Two clicks on one element within `MERGE_MS` are one: the second says whether to drop it. */
export function usageMerger() {
  let last: { el: EventTarget | null; at: number } | null = null;
  return (el: EventTarget | null, at: number): boolean => {
    const same = last !== null && last.el === el && at - last.at < MERGE_MS;
    last = { el, at };
    return same;
  };
}

/** A command's id as it is traced. `go.<path>` is deduced from an address (`go.boards.k3x9ab`): when the router says that address is a
 * route with a parameter, the id becomes `go.<route name>` (`go.boards-id`), so that no id is kept. Any other id stays. */
export function usageCommandId(id: string, resolve: (path: string) => { name?: unknown; params: Record<string, unknown> } | null): string {
  if (!id.startsWith("go.")) return id;
  const route = resolve(`/${id.slice(3).split(".").join("/")}`);
  return route && typeof route.name === "string" && Object.keys(route.params).length > 0 ? `go.${route.name}` : id;
}

/** The time the Director is active: the sum of the gaps between their gestures, each bounded to `GAP_MS`, the tab visible at both.
 * The gesture that ends a visit is the next one's first: the time from arriving on a page to the first gesture there is that page's. */
export function usageActive() {
  let total = 0;
  let last: number | null = null;
  return {
    gesture(at: number, visible: boolean) {
      if (!visible) { last = null; return; }
      if (last !== null) total += Math.min(Math.max(at - last, 0), GAP_MS);
      last = at;
    },
    hidden() { last = null; },
    /** What was counted, and a fresh count (a visit ends). */
    take(): number { const ms = total; total = 0; return ms; },
  };
}

/** The decile of the content that the viewport has reached: 10 for a page that does not scroll. */
export const usageDecile = (top: number, height: number, client: number): number =>
  height <= client || height <= 0 ? 10 : Math.min(Math.max(Math.floor(((top + client) / height) * 10), 0), 10);

/** The deepest decile of a visit. */
export function usageDepth() {
  let max = 0;
  return {
    see(top: number, height: number, client: number) { max = Math.max(max, usageDecile(top, height, client)); },
    /** The maximum, and a fresh count (a visit ends). */
    take(): number { const m = max; max = 0; return m; },
  };
}

type Seeing = { intersectionRatio: number; intersectionRect: { height: number }; rootBounds: { height: number } | null };
export const SEEN_MS = 1_000;   // a range of seeing shorter than this counts for nothing
export const MAX_BLOCKS = 50;

/** A fold is seen while it is open, the tab visible, and half of itself shows, or half of the viewport for one taller than it. */
export const usageFoldSeen = (e: Seeing, open: boolean, visible: boolean): boolean =>
  open && visible && (e.intersectionRatio >= 0.5 || (e.rootBounds !== null && e.rootBounds.height > 0 && e.intersectionRect.height >= e.rootBounds.height / 2));

/** The folds of a visit and the time each was seen, in ranges of `SEEN_MS` or more. A fold present is listed even when never seen (0). */
export function usageBlocks() {
  const total = new Map<string, number>();
  const since = new Map<string, number>();
  const stop = (name: string, at: number) => {
    const from = since.get(name);
    if (from === undefined) return;
    since.delete(name);
    if (at - from >= SEEN_MS) total.set(name, (total.get(name) ?? 0) + (at - from));
  };
  return {
    present(name: string) { if (usageWord(name) === name) total.set(name, total.get(name) ?? 0); },
    seen(name: string, yes: boolean, at: number) {
      if (!total.has(name)) return;
      if (yes) { if (!since.has(name)) since.set(name, at); } else stop(name, at);
    },
    /** A fold that left the page without being seen was never on it (the page that was left carried it over): it is not listed. */
    forget(name: string) { if (!since.has(name) && total.get(name) === 0) total.delete(name); },
    /** What was seen, the longest first and 50 names at most, and a fresh count (a visit ends). */
    take(at: number): Record<string, number> {
      for (const name of [...since.keys()]) stop(name, at);
      const out = Object.fromEntries([...total].sort((a, b) => b[1] - a[1]).slice(0, MAX_BLOCKS));
      total.clear();
      return out;
    },
  };
}

/** The shell's classes of width: the drawer at 900 px, the rail as a panel at 1100 px. */
export const usageWidth = (px: number): "narrow" | "medium" | "wide" => (px <= 900 ? "narrow" : px <= 1100 ? "medium" : "wide");

/** The page's rail, read on the page's own marks: `squeezed` when the page folds it for its room or its focus, whatever the Director
 * chose; `folded` when the Director's choice alone folds it. */
export function usageRail(root: ParentNode): UsageRail {
  const page = root.querySelector(".page[data-rail]");
  return !page ? "none" : page.hasAttribute("data-squeezed") ? "squeezed" : page.hasAttribute("data-folded") ? "folded" : "open";
}

/** The language of the page, two letters. */
export const usageLang = (root: { lang?: string }): string => (root.lang ?? "").slice(0, 2).toLowerCase().replace(/[^a-z]/g, "") || "xx";

const status = (e: unknown): number | undefined => (e as { status?: number; response?: { status?: number } })?.status ?? (e as { response?: { status?: number } })?.response?.status;

/** The batch: events wait here and leave when they reach half of either limit, every `FLUSH_MS`, or on demand (`flush(true)` at the
 * page's end, kept alive). A 404 stops the collection for good: the route is gone. Any other refusal drops the batch. */
export function usageBatch(send: (body: string, keepalive: boolean) => Promise<unknown>, limits: UsageLimits) {
  let events: UsageEvent[] = [];
  let bytes = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let stopped = false;
  const flush = (keepalive = false): void => {
    clearTimeout(timer);
    timer = undefined;
    if (!events.length) return;
    const body = JSON.stringify({ events });
    events = [];
    bytes = 0;
    send(body, keepalive).catch((e: unknown) => { if (status(e) === 404) stopped = true; });
  };
  return {
    add(event: UsageEvent) {
      if (stopped) return;
      events.push(event);
      bytes += new TextEncoder().encode(JSON.stringify(event)).length + 1;
      if (events.length >= limits.batch_events / 2 || bytes >= limits.batch_bytes / 2) flush();
      else timer ??= setTimeout(() => flush(), FLUSH_MS);
    },
    flush,
    get stopped() { return stopped; },
  };
}

/** What `GET /usage/digest` answers (written by hand: the gateway of an extension is not in the core's OpenAPI). `why` is empty when « Analyser » can; `markdown` is the text the agent reads, `figures` the same digest to draw. */
export type UsageDigest = { days: number; kept: number; since: string; events: number; board: string; why: string; markdown: string; figures: UsageFigures };
/** What `POST /usage/analyses` takes: the window and the exact text of the preview. */
export type UsageAnalysis = { days: number; markdown: string };

export const USAGE_WINDOWS = [1, 7, 30] as const;
/** The windows the Director may choose: those within the days kept. */
export const usageWindows = (kept: number): number[] => USAGE_WINDOWS.filter((n) => n <= kept);
