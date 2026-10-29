// Les versions du moteur, de la console et de l'instance, et lesquelles sont en retard. Sans dépendance Nuxt : importable par les tests.
import type { Snapshot } from "@contract";

export const VERSION_KEYS = ["core", "console", "instance"] as const;

export const versionsOf = (versions: Snapshot["versions"] | undefined, brandName: string | undefined) =>
  ([["core", "Moteur", versions?.core], ["console", "Console", versions?.console], ["instance", `Instance ${brandName ?? ""}`.trim(), versions?.instance]] as const)
    .filter(([, , v]) => v)
    .map(([key, name, v]) => ({ key, name, running: v!.running.slice(0, 7), latest: (v!.latest ?? "").slice(0, 7), behind: v!.behind }));

// Les composants dont on sait qu'ils sont en retard (« unknown » n'en est pas un).
export const laggingOf = (versions: Snapshot["versions"] | undefined) => VERSION_KEYS.filter((k) => versions?.[k]?.behind === true);
