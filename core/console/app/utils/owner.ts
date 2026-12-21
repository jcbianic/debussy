import type { Tongue } from "./format.ts";
export interface OwnerShown { icon: string; label: string; to?: string }
export type OwnerResolver = (ref: string, name: string) => OwnerShown | undefined;
export type Owners = Readonly<Record<string, OwnerResolver>>;

export function ownerShown(owners: Owners, key: string, name: string, { t }: Tongue): OwnerShown {
  const [kind = "", ...rest] = key.split(":");
  const ref = rest.join(":");
  if (kind === "director") return { icon: "i-lucide-user-round", label: t("shell.owner.director") };
  const shown = owners[kind]?.(ref, name);
  if (shown) return shown;
  return { icon: kind === "assignment" ? "i-lucide-briefcase" : "i-lucide-circle-dot", label: name || key };
}
