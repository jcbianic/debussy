import { computed, inject, onBeforeUnmount, provide, shallowReactive, shallowRef, type ComputedRef, type InjectionKey, type Ref, type ShallowRef } from "vue";

export interface RailFlag { kind: "awaits" | "new" | "other"; label: string }
export interface RailSection { readonly name: string; readonly icon: string; readonly title: string; readonly flag?: RailFlag; readonly alert?: { count: string | number; label: string }; open: Ref<boolean>; el: Readonly<Ref<HTMLElement | null>> }
/** What a folded rail draws of a section. */
export type RailIcon = Pick<RailSection, "name" | "icon" | "title" | "flag" | "alert">;
interface Rail { sections: RailSection[]; peek: ShallowRef<RailSection | null>; into: ShallowRef<HTMLElement | null>; shown: () => boolean }
const RAIL_SECTIONS: InjectionKey<Rail> = Symbol("rail-sections");

/** `shown`: whether the rail shows its sections, or their icons alone (folded), or nothing (a panel that is closed). */
export function provideRailSections(shown: () => boolean) {
  const sections = shallowReactive<RailSection[]>([]);
  const peek = shallowRef<RailSection | null>(null), into = shallowRef<HTMLElement | null>(null);
  provide(RAIL_SECTIONS, { sections, peek, into, shown });
  const ordered = computed(() => [...sections].sort((a, b) => (a.el.value && b.el.value ? (a.el.value.compareDocumentPosition(b.el.value) & 4 ? -1 : 1) : 0)));
  return {
    sections: ordered, peek, into,
    toggle(s: RailSection) { if (peek.value === s) peek.value = null; else { s.open.value = true; peek.value = s; } },
    close() { peek.value = null; },
    show(name: string, state: { narrow: boolean; folded: boolean }): RailShow {
      const s = ordered.value.find((x) => x.name === name), how = railShow(state, !!s);
      if (s && how !== "none") s.open.value = true;
      if (s && how === "peek") peek.value = s;
      return how;
    },
  };
}

export type RailSections = ReturnType<typeof provideRailSections>;

export type RailShow = "panel" | "peek" | "open" | "none";
const railShow = (state: { narrow: boolean; folded: boolean }, found: boolean): RailShow => (!found ? "none" : state.narrow ? "panel" : state.folded ? "peek" : "open");

export function useRailSection(section: RailSection): { peeked: ComputedRef<boolean>; into: ComputedRef<HTMLElement | null>; shown: () => boolean } | null {
  const rail = inject(RAIL_SECTIONS, null);
  if (!rail) return null;
  rail.sections.push(section);
  onBeforeUnmount(() => {
    const i = rail.sections.indexOf(section);
    if (i >= 0) rail.sections.splice(i, 1);
    if (rail.peek.value === section) rail.peek.value = null;
  });
  return { peeked: computed(() => rail.peek.value === section), into: computed(() => rail.into.value), shown: rail.shown };
}

/** Escape closes the popover unless an element of the section took it already (a mention menu, the composer's proposal). */
export const railEscapes = (e: Pick<KeyboardEvent, "key" | "defaultPrevented">): boolean => e.key === "Escape" && !e.defaultPrevented;

export const railOutside = (target: Node | null, ...inside: (Node | null)[]): boolean => !inside.some((n) => n && target && n.contains(target));

/** Whether the focus goes back to the icon as the popover closes: it was in the popover, or nowhere (`body`). A click outside that took it elsewhere keeps it. */
export const railRefocus = (active: Element | null, popover: Element | null, body: Element | null): boolean => !active || active === body || !!popover?.contains(active);

export function railPlace(icon: { left: number; top: number }, popover: { width: number; height: number }, win: { width: number; height: number }, gap = 10, margin = 12) {
  const maxHeight = Math.max(0, win.height - 2 * margin);
  const height = Math.min(popover.height, maxHeight);
  return { left: Math.max(margin, Math.min(icon.left - gap - popover.width, win.width - margin - popover.width)), top: Math.max(margin, Math.min(icon.top, win.height - margin - height)), maxHeight };
}

const RAIL = 320, RAIL_WIDE = 480, RAIL_MARGIN = 24;

/** Whether a page's content would have less room than it `needs` beside its rail's column, in a page `width` wide less its side `padding`:
 * then the rail folds for room (AppPage's `needs`, a board's columns). Nothing needed, never. `wide`: the column is the wide one. */
export const railSqueezed = (width: number, padding: number, needs: number, wide = false): boolean => needs > 0 && width - padding - (wide ? RAIL_WIDE : RAIL) - RAIL_MARGIN < needs;

const SIDEBAR = 304, SIDEBAR_FOLDED = 68, PAGE_PADDING = 56, DRAWER = 900, RAIL_FOLDED = 48, RAIL_DRAWER = 1100;
const besideSidebar = (window: number, folded: boolean): number => window - (window <= DRAWER ? 0 : folded ? SIDEBAR_FOLDED : SIDEBAR);

export const railSqueezedIn = (window: number | null, folded: boolean, needs: number): boolean | null =>
  window ? railSqueezed(besideSidebar(window, folded), PAGE_PADDING, needs) : null;

/** What the content of a page with a rail has in a window `window` wide, as the sheet lays it out (page.css): what is drawn by its own width is drawn on it before it is measured. */
export const pageRoom = (window: number, folded: { sidebar: boolean; rail: boolean }): number =>
  besideSidebar(window, folded.sidebar) - PAGE_PADDING - (window <= RAIL_DRAWER ? 0 : (folded.rail ? RAIL_FOLDED : RAIL) + RAIL_MARGIN);

export const railName = (s: Pick<RailSection, "title" | "flag" | "alert">): string => [s.title, s.flag?.label ?? s.alert?.label].filter(Boolean).join(" · ");

export const railStep = (key: string, at: number, n: number): number => (key === "ArrowDown" ? (at + 1) % n : key === "ArrowUp" ? (at - 1 + n) % n : -1);
