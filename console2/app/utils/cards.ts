// Le snapshot du cœur en cartes, étapes et contextes de la console. Fonctions pures : l'instant est passé, rien n'est lu de l'horloge.
// Fichier sans dépendance Nuxt : importable par les tests (node --test).
import type { CardView, Snapshot } from "@contract";
import type { Card, StepId } from "../data/types.ts";
import { cardStopped } from "./deliveryStatus.ts";

const MIN = 60_000;
const STEP_HINTS: Record<string, string> = {
  framing: "L'agent rédige le cadrage", "awaiting-verdict": "Attend ton go", building: "Une session construit", validation: "Attend ton œil sur l'avant/après", "go-sent": "Go donné : aucune session ne tourne encore", review: "Revue indépendante",
  landing: "PR de la carte : rebase, tests, fusion", delivered: "PR fusionnée dans main", rejected: "Refusé au verdict", closed: "Fermée avant la fin",
};
const CONTEXT_COLORS: Record<string, string> = { self: "var(--sk-accent)", data: "var(--sk-info)", tempo: "var(--sk-human)", libon: "var(--sk-info)", perso: "var(--sk-human)" };

const stoppedProp = (c: CardView) => {
  const stopped = cardStopped(c);
  return stopped ? { stopped } : {};
};
export const toCard = (c: CardView, nowMs: number): Card => ({
  context: c.context,
  theme: c.theme,
  task: c.task,
  step: c.step as StepId,
  sinceMin: Math.max(0, (nowMs - Date.parse(c.since)) / MIN),
  title: c.title ?? c.task,
  description: c.description,
  trigger: c.framing?.fields.trigger ?? "",
  framing: c.framing && { version: c.framing.version, status: c.framing.status, fields: c.framing.fields as unknown as NonNullable<Card["framing"]>["fields"] },
  session: c.session,
  where: c.where,
  pr: c.pr,
  unpublished: c.unpublished,
  publishPr: c.publishPr,
  awaitingMerge: c.awaitingMerge,
  rev: c.rev,
  blocked: c.blocked,
  testQueue: c.testQueue,
  landing: c.landing,
  deliveryMin: c.deliveryMs === undefined ? undefined : Math.round(c.deliveryMs / MIN),
  ...stoppedProp(c),
});
export const stepsOf = (steps: Snapshot["steps"]) => steps.map((s) => ({ id: s.id as StepId, label: s.label, hint: STEP_HINTS[s.id] ?? "" }));
export const contextsOf = (contexts: Snapshot["contexts"]) => contexts.map((c) => ({ id: c.id, label: c.label, hint: "", color: CONTEXT_COLORS[c.id] ?? "var(--sk-ink3)" }));

// Un titre de carte est une étiquette, pas une phrase : 48 caractères au plus, coupé à un mot.
export const TITLE_MAX = 48;
export const shortTitle = (text: string) => {
  const t = text.trim().replace(/\s+/g, " ").split(/[.:\n]/)[0]!.trim();
  if (t.length <= TITLE_MAX) return t;
  const cut = t.slice(0, TITLE_MAX + 1);
  return (cut.slice(0, cut.lastIndexOf(" ") > 20 ? cut.lastIndexOf(" ") : TITLE_MAX)).trimEnd() + "…";
};

export const stepLabel = (id: string) => ({ framing: "Cadrage", "awaiting-verdict": "À trancher", building: "Construction", validation: "À valider", "go-sent": "Go transmis", review: "Review", landing: "Atterrissage", delivered: "Livré", rejected: "Rejeté", closed: "Fermé" } as Record<string, string>)[id] ?? id;
export const stepTint = (id: string) => `var(--st-${id})`;
