import type { NavItem, NavSection } from "./nav.ts";

export type Landmark = "house" | "moon" | "peaks" | "bank" | "boat" | "heron";

export interface Mark { x: number; y: number; side: "up" | "down"; reach?: number; end?: true }

const LANDMARKS: Readonly<Record<Landmark, Mark>> = {
  house: { x: 212, y: 277, side: "up" },
  moon: { x: 240, y: 190, side: "up" },
  peaks: { x: 330, y: 264, side: "up" },
  bank: { x: 414, y: 246, side: "up", end: true },
  boat: { x: 142, y: 318, side: "up" },
  heron: { x: 100, y: 348, side: "up", reach: 20 },
};

export interface Sign { landmark: Landmark; mark: Mark; items: NavItem[] }
export interface Hub { signs: Sign[]; shore: NavItem[] }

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

export const SIGNS = [3, 4, 5, 6, 7, 8]
  .map((k) => `(min-width: ${Math.max(384 * k, 480 * (k - 1) + 1)}px) and (max-width: ${480 * k}px) and (min-height: ${200 * k}px) and (max-height: ${432 * k}px)`)
  .join(", ");
