// L'onglet Écrans de la démo (fils de fer simulés) tel qu'il se montre : fraîcheur d'une capture, configurations offertes, retours ancrés sur un écran et leurs
// repères numérotés. Sans Vue ni passerelle (composables/useScreensOrchestrator donne les faits, components/card/ScreensView.vue affiche). Sur un cœur, l'onglet
// est ProofImages (utils/proofsView).
import type { ArtifactComment, Device, Lang, ShotKey, ThemeMode, VisualEvidence } from "../data/types.ts";
import { proofCfgLabel } from "./proofsView.ts";

export type ScreenConfig = { d: Device; l: Lang; t: ThemeMode };

// Une capture est périmée quand la branche a avancé depuis son commit.
export const shotIsStale = (visual: VisualEvidence | undefined, k: ShotKey): boolean => !!visual && k.commit !== visual.head;
// Toutes les configurations d'un écran clé : appareil × langue × thème.
export const screenCombos = (k: ShotKey | undefined): ScreenConfig[] => (k ? k.devices.flatMap((d) => k.langs.flatMap((l) => k.themes.map((t) => ({ d, l, t })))) : []);
export const sameConfig = (c: ScreenConfig, d: Device, l: Lang, t: ThemeMode): boolean => c.d === d && c.l === l && c.t === t;
// La clé d'une configuration, préfixe de toute cible de retour : "<clé>|<appareil>|<langue>|<thème>".
export const screenPrefix = (keyId: string | undefined, d: Device, l: Lang, t: ThemeMode): string => `${keyId}|${d}|${l}|${t}`;
// La cible d'un retour sur un repère : le préfixe, puis "x,y".
export const pinTarget = (prefix: string, x: number, y: number): string => `${prefix}|${x},${y}`;

export type ScreenNote = { c: ArtifactComment; cfg: string; here: boolean; x?: number; y?: number; pos: boolean; n: number };

// Les retours sur les écrans de cette clé, dans l'ordre ; les repères (ceux qui ont une position, dans la configuration choisie) sont numérotés dans cet ordre.
// Commentaires ancrés : target = "<clé>|<appareil>|<langue>|<thème>[|x,y]".
export function screenNotes(comments: ArtifactComment[], keyId: string | undefined, prefix: string): ScreenNote[] {
  let n = 0;
  return comments.filter((c) => c.scope === "screen" && c.target.startsWith(`${keyId}|`)).map((c) => {
    const [, d, l, th, pos] = c.target.split("|");
    const [x, y] = (pos ?? "").split(",").map(Number);
    const here = c.target.startsWith(prefix) && (c.target === prefix || c.target.startsWith(`${prefix}|`));
    const p = !!pos;
    return { c, cfg: proofCfgLabel({ device: d as Device, lang: l as Lang, theme: th as ThemeMode }), here, x, y, pos: p, n: here && p ? ++n : 0 };
  });
}
export const screenPins = (notes: ScreenNote[]): { x: number; y: number; n: number }[] => notes.filter((r) => r.n).map((r) => ({ x: r.x!, y: r.y!, n: r.n }));

// Cliquer la revue déjà choisie la retire.
export const toggledReview = (current: "ok" | "retry" | undefined, v: "ok" | "retry"): "ok" | "retry" | undefined => (current === v ? undefined : v);

export type ScreensFacts = {
  visual: VisualEvidence | undefined;
  comments: ArtifactComment[];
  draftCount: number;
  reviews: Record<string, "ok" | "retry" | undefined>;
};
export type ScreensVM = {
  visual: VisualEvidence | undefined;
  keys: ShotKey[];
  comments: ArtifactComment[];
  draftCount: number;
  stale: (k: ShotKey) => boolean;
  review: (k: ShotKey) => "ok" | "retry" | undefined;
};
export function presentScreens(f: ScreensFacts): ScreensVM {
  return { visual: f.visual, keys: f.visual?.keys ?? [], comments: f.comments, draftCount: f.draftCount, stale: (k) => shotIsStale(f.visual, k), review: (k) => f.reviews[k.id] };
}
