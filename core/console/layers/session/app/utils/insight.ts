// Ce que le rail d'une session montre de ce que les runs ont fait, sans Vue ni Nuxt : le niveau du contexte, les totaux des fichiers modifiés.
// Testé par `pnpm test`.
import type { Tone } from "~/utils/tone";
import type { ChangeView, ContextView } from "./sessions.ts";

/** Le remplissage du contexte, de 0 à 1 (au-delà de la fenêtre : 1). */
export const contextShare = (c: ContextView) => (c.window > 0 ? Math.min(1, c.used / c.window) : 0);

/** La teinte du remplissage : calme jusqu'à 70 %, à surveiller jusqu'à 85 %, au-delà il va falloir compacter ou finir. */
export const contextTone = (share: number): Tone => (share >= 0.85 ? "bad" : share >= 0.7 ? "warn" : "ok");

/** Ce que les runs ont changé, en tout : les fichiers, les lignes ajoutées, les lignes retirées. */
export const changeTotals = (changes: readonly ChangeView[]) => ({
  files: changes.length,
  added: changes.reduce((t, c) => t + c.added, 0),
  removed: changes.reduce((t, c) => t + c.removed, 0),
});

/** Le nom d'un fichier et son dossier, pour les montrer l'un sous l'autre. */
export function splitPath(path: string): { name: string; dir: string } {
  const i = path.lastIndexOf("/");
  return i < 0 ? { name: path, dir: "" } : { name: path.slice(i + 1), dir: path.slice(0, i) };
}
