// Le grill lu au cœur : la commande que le choix du Directeur devient (`grill-answer`, `grill-visual` de la passerelle), sans Vue pour se tester
// avec node --test. Les choix sont ceux de la v1 (bridge/console/app.js, grill) : une option (sa clé), agree, other, no, dig, later ; « Montre-moi »
// n'est pas une réponse.
import type { ReleaseCommand } from "../../contract-guildery/releases.ts";
import type { GrillQuestion } from "./releases.ts";

export const GRILL_NOTE_MAX = 3000;
export type GrillChoice = "agree" | "other" | "no" | "dig" | "later" | "visual" | (string & {});   // ou la clé d'une option
// La note est obligatoire pour « Autrement » (refus de la v1 : « une note est requise pour répondre autrement »).
export const needsNote = (choice: GrillChoice) => choice === "other";

export type GrillBuild = { ok: true; command: Extract<ReleaseCommand, { kind: "grill-answer" | "grill-visual" }> } | { ok: false; error: string };

export function grillCommand(releaseId: string, q: Pick<GrillQuestion, "id" | "options">, choice: GrillChoice, note: string, say: { noteRequired: string; noteTooLong: string }): GrillBuild {
  const n = note.trim();
  if (n.length > GRILL_NOTE_MAX) return { ok: false, error: say.noteTooLong };
  if (choice === "visual") return { ok: true, command: { kind: "grill-visual", id: releaseId, question: q.id, ...(n ? { note: n } : {}) } };
  if (needsNote(choice) && !n) return { ok: false, error: say.noteRequired };
  return { ok: true, command: { kind: "grill-answer", id: releaseId, question: q.id, key: choice, ...(n ? { note: n } : {}) } };
}

// Sans option, « D'accord » n'existe que s'il y a une recommandation à suivre (comme la v1) ; avec des options, on choisit la clé.
export const canAgree = (q: Pick<GrillQuestion, "options" | "rec">) => !q.options.length && !!q.rec;
