// L'onglet Pistes d'une carte tel qu'il se montre : la piste choisie, celles qu'on peut encore choisir, les retours par piste, et ce que l'explorateur
// d'écrans affiche pour la piste courante et sa voisine de comparaison. Sans Vue ni passerelle (composables/usePistesOrchestrator donne les faits,
// components/card/PistesView.vue affiche).
import type { CardMode } from "./cardMode.ts";
import type { ArtifactComment, Piste, PisteSet } from "../data/types.ts";

export type PistesFacts = {
  set: PisteSet | undefined;
  mode: CardMode;
  canPick: boolean;                       // le cœur accepte `choose-piste`
  sending: boolean;
  comments: ArtifactComment[];            // les retours d'artefacts de la carte (démo)
  draftCount: number;
};

export type PistesVM = {
  set: PisteSet | undefined;
  pistes: Piste[];
  chosen?: Piste;
  mode: CardMode;
  canPick: boolean;
  sending: boolean;
  draftCount: number;
  // Sur un cœur, le choix se fait une fois ; en démo mock, il se change.
  locked: Record<string, boolean>;
  commentsOf: Record<string, ArtifactComment[]>;
  // Sur un cœur, tant qu'aucune piste n'est choisie, on dit que le choix est unique et ne relance rien.
  singleChoiceNote: boolean;
};

export function presentPistes(f: PistesFacts): PistesVM {
  const pistes = f.set?.pistes ?? [];
  const chosenId = f.set?.chosen;
  const locked: Record<string, boolean> = {};
  const commentsOf: Record<string, ArtifactComment[]> = {};
  for (const p of pistes) {
    locked[p.id] = f.mode.choiceIsFinal ? !!chosenId || f.sending : p.id === chosenId;
    commentsOf[p.id] = f.comments.filter((c) => c.scope === "piste" && c.target === p.id);
  }
  return {
    set: f.set, pistes, chosen: pistes.find((p) => p.id === chosenId), mode: f.mode, canPick: f.canPick, sending: f.sending, draftCount: f.draftCount,
    locked, commentsOf, singleChoiceNote: f.mode.choiceIsFinal && !chosenId,
  };
}

// La piste affichée : celle qu'on a ouverte, sinon la première.
export const currentPiste = (pistes: Piste[], id: string): Piste | undefined => pistes.find((p) => p.id === id) ?? pistes[0];
// La piste comparée : celle qu'on a choisie si ce n'est pas la courante, sinon la première autre.
export const otherPiste = (pistes: Piste[], id: string, cur: Piste | undefined): Piste | undefined =>
  pistes.find((p) => p.id === id && p.id !== cur?.id) ?? pistes.find((p) => p.id !== cur?.id);
// Le nombre d'écrans que parcourt l'explorateur : celui de la plus longue des deux pistes en comparaison.
export const screenCount = (cur: Piste | undefined, other: Piste | undefined, compare: boolean): number => {
  const a = cur?.screens.length ?? 0;
  return compare && other ? Math.max(a, other.screens.length) : a;
};
// L'écran de la piste à la position `idx` (bornée à sa longueur).
export const screenAt = (p: Piste | undefined, idx: number) => p?.screens[Math.min(idx, (p?.screens.length ?? 1) - 1)];
// Pas de `delta` dans `count` écrans, avec bouclage ; sans rien à parcourir, on reste.
export const stepIndex = (idx: number, delta: number, count: number): number => (count > 1 ? (idx + delta + count) % count : idx);

// Ce que dit le toast d'un choix réussi.
export const chosenNote = (mode: CardMode): string => (mode.choiceIsFinal ? "Lu à la prochaine itération de build : le choix ne relance rien." : "Le cadrage retiendra cette direction.");
export const sentNote = (n: number): string => `${n} retour${n > 1 ? "s" : ""} renvoyé${n > 1 ? "s" : ""} à la session`;
