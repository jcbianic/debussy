import type { Tongue } from "./format.ts";
import { isDirectorKey } from "./role.ts";

/** What a delegation works for in the end, as its view gives it: the opaque key of it, and its name. */
export type Place = { key: string; name: string };
export interface OwnerShown { icon: string; label: string; to?: string }
export type OwnerResolver = (ref: string, name: string) => OwnerShown | undefined;
export type Owners = Readonly<Record<string, OwnerResolver>>;

export function ownerShown(owners: Owners, key: string, name: string, tongue: Tongue, place?: Place): OwnerShown {
  const { t } = tongue;
  const [kind = "", ...rest] = key.split(":");
  const ref = rest.join(":");
  if (kind === "director") return { icon: "i-lucide-user-round", label: t("shell.owner.director") };
  if (kind === "assignment" && place?.key) {   // a delegation: its owner is a mission, whose name says nothing; what that mission works for does
    const { label, to } = ownerShown(owners, place.key, place.name, tongue);
    return { icon: "i-lucide-briefcase", label: isDirectorKey(place.key) ? t("shell.owner.forDirector") : t("shell.owner.for", { name: label }), ...(to ? { to } : {}) };
  }
  const shown = owners[kind]?.(ref, name);
  if (shown) return shown;
  return { icon: kind === "assignment" ? "i-lucide-briefcase" : "i-lucide-circle-dot", label: name || key };
}

/** Who asked for something: a Director by their name, « Directeur » when they are anonymous or their account is gone, anyone else by the name the view gives. */
export const requesterShown = (key: string, name: string, { t }: Tongue): string => (isDirectorKey(key) && (!name || key.split(":").includes(name)) ? t("shell.owner.director") : name || key);
