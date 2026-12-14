// The sections of a page's rail, plain Vue (no Nuxt): AppPageRail provides the list, each BaseFold drawn inside it declares itself to
// it, and the rail folded into a gutter shows an icon per section. A BaseFold outside a rail declares nothing.
import { computed, inject, onBeforeUnmount, provide, shallowReactive, shallowRef, type ComputedRef, type InjectionKey, type Ref, type ShallowRef } from "vue";

/** A section of a rail, as the folded rail shows it: its icon and its title, its `flag` (what awaits the Director) and its `alert` (a count with a tone: the state alone, never an inventory), and what it takes to open it and go to it. */
export interface RailFlag { kind: "awaits" | "new"; label: string }
export interface RailSection { readonly name: string; readonly icon: string; readonly title: string; readonly flag?: RailFlag; readonly alert?: { count: string | number; label: string }; open: Ref<boolean>; el: Readonly<Ref<HTMLElement | null>> }
/** The rail's state beside its sections: the one section shown alone in the popover (`peek`: the folded rail's icon opens it) and the element that receives its body.
 * Every decision about it (open, replace, close) is made here or in AppPageRail, never in a section nor in a page. */
interface Rail { sections: RailSection[]; peek: ShallowRef<RailSection | null>; into: ShallowRef<HTMLElement | null> }
const RAIL_SECTIONS: InjectionKey<Rail> = Symbol("rail-sections");

/** For a page's rail: the sections that declare themselves to it, in the order they are drawn, and its popover (`peek`). */
export function provideRailSections() {
  const sections = shallowReactive<RailSection[]>([]);
  const peek = shallowRef<RailSection | null>(null), into = shallowRef<HTMLElement | null>(null);
  provide(RAIL_SECTIONS, { sections, peek, into });
  // A section that appears later (a `v-if`) declares itself last: the order is the document's.
  const ordered = computed(() => [...sections].sort((a, b) => (a.el.value && b.el.value ? (a.el.value.compareDocumentPosition(b.el.value) & 4 ? -1 : 1) : 0)));
  return {
    sections: ordered, peek, into,
    /** An icon: opens its section alone, open and left open (a page that reads a section only when it is open reads it); the same icon again closes it; another one replaces it. */
    toggle(s: RailSection) { if (peek.value === s) peek.value = null; else { s.open.value = true; peek.value = s; } },
    close() { peek.value = null; },
    /** A page's request (`asideShow`): the section `name` is made open, and shown alone in the popover when the rail is a folded column; the rail says how it was answered (`railShow`) and the layout does the rest (the panel opens, the section comes into view). */
    show(name: string, state: { narrow: boolean; folded: boolean }): RailShow {
      const s = ordered.value.find((x) => x.name === name), how = railShow(state, !!s);
      if (s && how !== "none") s.open.value = true;
      if (s && how === "peek") peek.value = s;
      return how;
    },
  };
}

/** How the rail answers a page's request to show one of its sections: `panel` (under 1100 px: the panel opens on it), `peek` (a folded column: the popover), `open` (an unfolded column: the section itself), `none` (it holds no such section). The page asks, the rail decides. */
export type RailShow = "panel" | "peek" | "open" | "none";
const railShow = (state: { narrow: boolean; folded: boolean }, found: boolean): RailShow => (!found ? "none" : state.narrow ? "panel" : state.folded ? "peek" : "open");

/** For a section: inside a rail, it declares itself to it while it is mounted and learns whether it is in the popover (then its body goes to `into`); elsewhere, nothing (null). */
export function useRailSection(section: RailSection): { peeked: ComputedRef<boolean>; into: ComputedRef<HTMLElement | null> } | null {
  const rail = inject(RAIL_SECTIONS, null);
  if (!rail) return null;
  rail.sections.push(section);
  onBeforeUnmount(() => {
    const i = rail.sections.indexOf(section);
    if (i >= 0) rail.sections.splice(i, 1);
    if (rail.peek.value === section) rail.peek.value = null;   // the section shown goes: so does its popover
  });
  return { peeked: computed(() => rail.peek.value === section), into: computed(() => rail.into.value) };
}

/** Escape closes the popover unless an element of the section took it already (a mention menu, the composer's proposal). */
export const railEscapes = (e: Pick<KeyboardEvent, "key" | "defaultPrevented">): boolean => e.key === "Escape" && !e.defaultPrevented;

/** Whether a press at `target` is outside the popover and the gutter: then it closes the popover. */
export const railOutside = (target: Node | null, ...inside: (Node | null)[]): boolean => !inside.some((n) => n && target && n.contains(target));

/** Whether the focus goes back to the icon as the popover closes: it was in the popover, or nowhere (`body`). A click outside that took it elsewhere keeps it. */
export const railRefocus = (active: Element | null, popover: Element | null, body: Element | null): boolean => !active || active === body || !!popover?.contains(active);

/** Where the popover goes: at the left of its icon, `gap` away, its top on the icon's, held in the window by `margin` (it scrolls alone past `maxHeight`). */
export function railPlace(icon: { left: number; top: number }, popover: { width: number; height: number }, win: { width: number; height: number }, gap = 10, margin = 12) {
  const maxHeight = Math.max(0, win.height - 2 * margin);
  const height = Math.min(popover.height, maxHeight);
  return { left: Math.max(margin, Math.min(icon.left - gap - popover.width, win.width - margin - popover.width)), top: Math.max(margin, Math.min(icon.top, win.height - margin - height)), maxHeight };
}

/** The rail's column, 320 (480 for a page that reads long in it, AppPage's `railWide`: page.css holds the same two numbers), plus the right margin of the main column beside it (page.css): what a page with a rail gives it of its width. */
const RAIL = 320, RAIL_WIDE = 480, RAIL_MARGIN = 24;

/** Whether a page's content would have less room than it `needs` beside its rail's column, in a page `width` wide less its side `padding`:
 * then the rail folds for room (AppPage's `needs`, a board's columns). Nothing needed, never. `wide`: the column is the wide one. */
export const railSqueezed = (width: number, padding: number, needs: number, wide = false): boolean => needs > 0 && width - padding - (wide ? RAIL_WIDE : RAIL) - RAIL_MARGIN < needs;

/** The sidebar's columns (shell.css) and a page's side padding (page.css): what the window gives a page before it is measured. */
const SIDEBAR = 304, SIDEBAR_FOLDED = 68, PAGE_PADDING = 56, DRAWER = 900;   // up to `DRAWER` px the sidebar is a drawer over the page

/** `railSqueezed` before the page is measured, from the window's width (the shell wrote it in a cookie: the server knows it too) and the sidebar's fold: the first draw is the right one.
 * `null` when the window is not known: no decision, the measure makes it. */
export const railSqueezedIn = (window: number | undefined, folded: boolean, needs: number): boolean | null =>
  window ? railSqueezed(window - (window <= DRAWER ? 0 : folded ? SIDEBAR_FOLDED : SIDEBAR), PAGE_PADDING, needs) : null;

/** What a gutter icon is called, in full: the section's title, then what it says of its state (its flag, else its alert), or the title alone. */
export const railName = (s: Pick<RailSection, "title" | "flag" | "alert">): string => [s.title, s.flag?.label ?? s.alert?.label].filter(Boolean).join(" · ");

/** The icon the arrow `key` moves to from `at` among `n`, round: ↑ before, ↓ after; any other key moves nowhere (-1). */
export const railStep = (key: string, at: number, n: number): number => (key === "ArrowDown" ? (at + 1) % n : key === "ArrowUp" ? (at - 1 + n) % n : -1);
