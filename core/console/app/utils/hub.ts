// The hub (docs/GLOSSARY.md): the waiting screen opened from the console, where each place to go hangs on a thing of the lake, and what
// hangs nowhere waits on the shore, the legend. Without Vue: `hubOf` (what hangs where, and at which pixel of the lake) and `SIGNS` (the
// windows that show every landmark). Drawn by components/app/CurtainHub.vue; tested by `pnpm test`.
import type { NavItem, NavSection } from "./nav.ts";

/** A thing of the lake a sign hangs on. */
export type Landmark = "house" | "moon" | "peaks" | "bank" | "boat" | "heron";

/** Where a sign hangs, in pixels of the lake's world (scripts/curtain/scene.mjs): its post rises (`up`) or falls (`down`) from the point,
 * `reach` pixels long (10 by default), and its tag starts a fifth of its width left of the post or, near the right edge, ends at it (`end`). */
export interface Mark { x: number; y: number; side: "up" | "down"; reach?: number; end?: true }

/** The landmarks, in the reading order of the signs: the house's roof, the moon's left limb, the far peaks in the gap, the poplars of the
 * right bank, the fisherman's hat, the heron's head (its post longer, its tag above the boat's bow). */
const LANDMARKS: Readonly<Record<Landmark, Mark>> = {
  house: { x: 212, y: 277, side: "up" },
  moon: { x: 240, y: 190, side: "up" },
  peaks: { x: 330, y: 264, side: "up" },
  bank: { x: 414, y: 246, side: "up", end: true },
  boat: { x: 142, y: 318, side: "up" },
  heron: { x: 100, y: 348, side: "up", reach: 20 },
};

/** A sign: a landmark and the entries that hang on it (a board each on the bank). */
export interface Sign { landmark: Landmark; mark: Mark; items: NavItem[] }
/** The hub: the signs, in the landmarks' order, and the shore, what hangs nowhere (in the sidebar's order), then the foot's links. */
export interface Hub { signs: Sign[]; shore: NavItem[] }

/** Each entry of the sidebar hangs where `hang` says (by the entry, or by its section), or waits on the shore; a landmark that nothing hangs on shows no sign. */
export function hubOf(sections: readonly NavSection[], foot: readonly NavItem[], hang: (item: NavItem, section: NavSection) => Landmark | undefined): Hub {
  const hung = new Map<Landmark, NavItem[]>(), shore: NavItem[] = [];
  for (const section of sections) for (const item of section.items) {
    const landmark = hang(item, section);
    if (landmark) hung.set(landmark, [...(hung.get(landmark) ?? []), item]);
    else shore.push(item);
  }
  const signs = (Object.keys(LANDMARKS) as Landmark[]).filter((l) => hung.has(l)).map((landmark) => ({ landmark, mark: LANDMARKS[landmark], items: hung.get(landmark)! }));
  return { signs, shore: [...shore, ...foot] };
}

/** The windows where every sign and the legend show on the lake: the scene's pixel is a whole `k` screen pixels, set by the width (the width
 * between 480(k-1) and 480k, the height under 432k), with 384 columns (the signs, framed, span x 75 to 430) and 200 rows of the scene (from the moon's tag
 * to the legend under the heron's), which holds the 16:9 laptop windows, 1536×864 included. hub.test.ts walks the windows these match and checks that each tag and the legend lie whole in the window, clear of one another.
 * Anywhere else (a phone, an ultra-wide) the signs stand in a column, the legend under it. */
export const SIGNS = [3, 4, 5, 6, 7, 8]
  .map((k) => `(min-width: ${Math.max(384 * k, 480 * (k - 1) + 1)}px) and (max-width: ${480 * k}px) and (min-height: ${200 * k}px) and (max-height: ${432 * k}px)`)
  .join(", ");
