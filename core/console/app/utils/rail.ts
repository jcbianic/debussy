// The sections of a page's rail, plain Vue (no Nuxt): AppPageRail provides the list, each BaseFold drawn inside it declares itself to
// it, and the rail folded into a gutter shows an icon per section. A BaseFold outside a rail declares nothing.
import { computed, inject, onBeforeUnmount, provide, shallowReactive, type InjectionKey, type Ref } from "vue";

/** A section of a rail, as the folded rail shows it: its icon and its title, its `flag` (what awaits the Director) and its `alert` (a count with a tone: the state alone, never an inventory), and what it takes to open it and go to it. */
export interface RailFlag { kind: "awaits" | "new"; label: string }
export interface RailSection { readonly icon: string; readonly title: string; readonly flag?: RailFlag; readonly alert?: { count: string | number; label: string }; open: Ref<boolean>; el: Readonly<Ref<HTMLElement | null>> }
const RAIL_SECTIONS: InjectionKey<RailSection[]> = Symbol("rail-sections");

/** For a page's rail: the sections that declare themselves to it, in the order they are drawn. */
export function provideRailSections() {
  const sections = shallowReactive<RailSection[]>([]);
  provide(RAIL_SECTIONS, sections);
  // A section that appears later (a `v-if`) declares itself last: the order is the document's.
  return computed(() => [...sections].sort((a, b) => (a.el.value && b.el.value ? (a.el.value.compareDocumentPosition(b.el.value) & 4 ? -1 : 1) : 0)));
}

/** For a section: inside a rail, it declares itself to it while it is mounted; elsewhere, nothing. */
export function useRailSection(section: RailSection) {
  const sections = inject(RAIL_SECTIONS, null);
  if (!sections) return;
  sections.push(section);
  onBeforeUnmount(() => { const i = sections.indexOf(section); if (i >= 0) sections.splice(i, 1); });
}

/** The rail's column, 320, plus the right margin of the main column beside it (page.css): what a page with a rail gives it of its width. */
const RAIL_WIDTH = 320 + 24;

/** Whether a page's content would have less room than it `needs` beside its rail's column, in a page `width` wide less its side `padding`:
 * then the rail folds for room (AppPage's `needs`, a board's columns). Nothing needed, never. */
export const railSqueezed = (width: number, padding: number, needs: number): boolean => needs > 0 && width - padding - RAIL_WIDTH < needs;

/** What a gutter icon is called, in full: the section's title, then what it says of its state (its flag, else its alert), or the title alone. */
export const railName = (s: Pick<RailSection, "title" | "flag" | "alert">): string => [s.title, s.flag?.label ?? s.alert?.label].filter(Boolean).join(" · ");

/** The icon the arrow `key` moves to from `at` among `n`, round: ↑ before, ↓ after; any other key moves nowhere (-1). */
export const railStep = (key: string, at: number, n: number): number => (key === "ArrowDown" ? (at + 1) % n : key === "ArrowUp" ? (at - 1 + n) % n : -1);
