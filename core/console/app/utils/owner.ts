// Whom a mission works for, as a person reads it: an icon, a name and, when there is a page for it, where it leads. The domain gives the name
// (`owner_name`: a card's title, a board's name, a mission's name); the console decides what it looks like. The layers of the bricks above
// (card, board) say how their own owners are shown, the layout hands them to the pages (`provideOwners`), and the Agent layer, which names no
// brick, only draws what it is given.
import type { Tongue } from "./format.ts";
export interface OwnerShown { icon: string; label: string; to?: string }
/** How a brick above shows one of its owners, from its reference (`89` of `card:89`) and the name the domain gave it. */
export type OwnerResolver = (ref: string, name: string) => OwnerShown | undefined;
/** The resolvers by the kind of owner they show (`card`, `board`). */
export type Owners = Readonly<Record<string, OwnerResolver>>;

/** An owner, shown: the Director, a mission (no page of its own) and a kind nobody resolves by its name; the others by their brick. */
export function ownerShown(owners: Owners, key: string, name: string, { t }: Tongue): OwnerShown {
  const [kind = "", ...rest] = key.split(":");
  const ref = rest.join(":");
  if (kind === "director") return { icon: "i-lucide-user-round", label: t("shell.owner.director") };
  const shown = owners[kind]?.(ref, name);
  if (shown) return shown;
  return { icon: kind === "assignment" ? "i-lucide-briefcase" : "i-lucide-circle-dot", label: name || key };
}
