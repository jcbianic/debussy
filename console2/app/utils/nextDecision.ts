// Après un Go (Cadrage) ou un Valider (À valider) donné sur la fiche : la carte suivante qui attend le même verdict sur le même tableau,
// tous thèmes confondus, dans l'ordre de la colonne (proposition 2026-11-04-d8). Fonction pure : la colonne est relevée avant l'envoi
// (le verdict déplace la carte décidée sans attendre le snapshot), relue ensuite sur l'état courant de chaque carte.
import type { Card } from "../data/types.ts";

export type QCard = Pick<Card, "task" | "step" | "blocked">;

// `column` : les cartes de la colonne de l'étape décidée, dans l'ordre du tableau, carte décidée comprise.
// On repart de la carte décidée et on fait le tour : la suivante qui est encore à la même étape, non bloquée, et n'est pas la décidée
// (le snapshot peut encore la montrer en attente). Aucune : `undefined` (retour au tableau).
export function nextDecision<C extends QCard>(column: readonly C[], decided: string, step: string): C | undefined {
  const i = column.findIndex((c) => c.task === decided);
  const ring = i < 0 ? column : [...column.slice(i + 1), ...column.slice(0, i)];
  return ring.find((c) => c.task !== decided && c.step === step && !c.blocked);
}

// Le tableau d'une carte : l'auto-amélioration pour le contexte `self`, la production pour les autres.
export const boardOf = (c: Pick<Card, "context">): "self" | "production" => (c.context === "self" ? "self" : "production");
