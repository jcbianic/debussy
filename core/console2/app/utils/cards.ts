// Le snapshot du cœur en cartes, étapes et contextes de la console. Fonctions pures : l'instant est passé, rien n'est lu de l'horloge.
// Fichier sans dépendance Nuxt : importable par les tests (node --test).
import type { CardView, Snapshot } from "@contract";
import type { ContextReadView, ProductionContextView } from "../../contract-guildery/production.ts";
import type { Card, StepId } from "../data/types.ts";
import { cardStopped } from "./deliveryStatus.ts";

const MIN = 60_000;
const STEP_HINTS: Record<string, string> = {
  framing: "L'agent rédige le cadrage", "awaiting-verdict": "Attend ton go", building: "Une session construit", validation: "Attend ton œil sur l'avant/après", "go-sent": "Go donné : aucune session ne tourne encore", review: "Revue indépendante",
  landing: "Branche prête ou PR ouverte : rebase, tests, fusion", delivered: "PR fusionnée dans main", rejected: "Refusé au verdict", closed: "Fermée avant la fin",
};
// Self is the accent; any other context (declared by the instance) takes a palette colour fixed by its id, so it never changes.
const CONTEXT_PALETTE = ["var(--sk-human)", "var(--sk-info)", "var(--sk-ink3)"];
export const contextColor = (id: string): string =>
  id === "self" ? "var(--sk-accent)" : CONTEXT_PALETTE[[...id].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) >>> 0, 0) % CONTEXT_PALETTE.length]!;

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
  scopeWait: c.scopeWait,
  orchestrated: c.orchestrated,
  waitingDirector: c.waitingDirector,
  totalMin: c.total && Math.max(0, ((c.total.until === undefined ? nowMs : Date.parse(c.total.until)) - Date.parse(c.total.since)) / MIN),
  costUsd: c.total?.costUsd,
  deliveryMin: c.deliveryMs === undefined ? undefined : Math.round(c.deliveryMs / MIN),
  ...stoppedProp(c),
});
// L'orchestrateur recadre (après une réponse ou « Ajuster ») : étape Cadrage, cadrage en ajustement ; la balle est chez AIOps, rien « à toi ».
export const reframing = (c: Pick<Card, "step" | "framing">) => c.step === "framing" && c.framing?.status === "adjusting";
export const stepsOf = (steps: Snapshot["steps"]) => steps.map((s) => ({ id: s.id as StepId, label: s.label, hint: STEP_HINTS[s.id] ?? "" }));
// Un contexte de production peut porter les étapes de son workflow (les colonnes de son board) et l'état de sa lecture GitHub
// (contract-guildery/production.ts) : repris seulement quand le cœur les sert.
export const contextsOf = (contexts: Snapshot["contexts"]) => (contexts as ProductionContextView[]).map((c) => ({
  id: c.id, label: c.label, hint: "", color: contextColor(c.id),
  ...(c.steps ? { steps: stepsOf(c.steps) } : {}),
  ...(c.read ? { read: c.read } : {}),
}));

// Le bandeau d'un board de production quand GitHub ne répond pas : rien quand la lecture est ok ou qu'il n'y a rien à lire. `hhmm` met
// une date ISO à l'heure locale (passé : la fonction reste pure). En cours (`pending`) : un mot, pas une alerte.
export type ReadBanner = { tone: "warn" | "info"; text: string };
export const readBanner = (label: string, read: ContextReadView | undefined, hhmm: (iso: string) => string): ReadBanner | null => {
  if (!read || read.state === "ok") return null;
  if (read.state === "pending") return { tone: "info", text: `${label} : lecture de GitHub en cours` };
  const why = read.reason ? ` (${read.reason}${read.failedAt ? `, ${hhmm(read.failedAt)}` : ""})` : "";
  if (read.state === "stale" && read.at) return { tone: "warn", text: `${label} : GitHub ne répond pas — dernières cartes de ${hhmm(read.at)}${why}` };
  return { tone: "warn", text: `${label} : GitHub ne répond pas — aucune carte lue${why}` };
};
export const hhmmLocal = (iso: string) => new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });

// Un titre de carte est une étiquette, pas une phrase : 48 caractères au plus, coupé à un mot.
export const TITLE_MAX = 48;
export const shortTitle = (text: string) => {
  const t = text.trim().replace(/\s+/g, " ").split(/[.:\n]/)[0]!.trim();
  if (t.length <= TITLE_MAX) return t;
  const cut = t.slice(0, TITLE_MAX + 1);
  return (cut.slice(0, cut.lastIndexOf(" ") > 20 ? cut.lastIndexOf(" ") : TITLE_MAX)).trimEnd() + "…";
};

export const stepLabel = (id: string) => ({ framing: "Cadrage", "awaiting-verdict": "À trancher", building: "Construction", validation: "À valider", "go-sent": "Go transmis", review: "Review", landing: "En atterrissage", delivered: "Livré", rejected: "Rejeté", closed: "Fermé" } as Record<string, string>)[id] ?? id;
export const stepTint = (id: string) => `var(--st-${id})`;

// La tuile d'une carte (CardTile) : ce qu'elle dit sous le titre et les cellules de son pied. Fonctions pures sur des entrées déjà calculées
// (chaînes et drapeaux) : la tuile garde le calcul de `stopCause_`, `queueLine`, `held`, `liveText`, et ces deux fonctions en tirent la décision.
export type TileMessageIn = {
  stopCause?: string;       // la cause de l'arrêt (livraison arrêtée, cadrage en échec, attente d'un créneau)
  queueLine?: string;       // la ligne de la file de tests
  retryable?: boolean;      // la suite de tests est coincée (`testQueue.retryable`) : sa ligne est alors la cause
  waitCta?: string;         // `waitingDirector.cta`
  blocker?: string;         // `card.blocker`
  orchestratorAsks?: boolean; // l'orchestrateur demande (hors validation) : sa raison est ce qui attend
  orchestratedWhy?: string; // `orchestrated.why`
  held?: string;            // Go en réserve : `orchestrated.why` quand `orchestrated.held`
  liveText?: string;        // la ligne vivante (sessions en cours)
};
export type TileMessage = { kind: "blocked" | "waiting" | "held" | "live"; text: string } | null;
// Priorité : bloquée (sa cause) > attend le Director > en réserve > ligne vivante ; rien quand il n'y a rien à dire.
export const tileMessage = (i: TileMessageIn): TileMessage => {
  const blocked = i.stopCause || (i.retryable ? i.queueLine : undefined);
  if (blocked) return { kind: "blocked", text: blocked };
  const waiting = i.waitCta || i.blocker || (i.orchestratorAsks ? i.orchestratedWhy : undefined);
  if (waiting) return { kind: "waiting", text: waiting };
  if (i.held) return { kind: "held", text: i.held };
  if (i.liveText) return { kind: "live", text: i.liveText };
  return null;
};

export type TileActionsIn = {
  blocked: boolean;   // `card.blocked`
  retryable: boolean; // `card.testQueue?.retryable`
  held: boolean;      // Go en réserve
  needsYou: boolean;  // la carte est à toi
  running: boolean;   // une session vivante tourne pour elle
  reframing: boolean; // l'orchestrateur recadre
  self: boolean;      // carte du Guildery (`context === "self"`)
  step: string;
  closable: boolean;  // `closable(card)`
};
export type TileAction = "retry" | "play" | "open" | "close";
// Les cellules du pied, dans l'ordre : « Relancer » (blocage ou suite coincée) ou « Faire avancer » (jamais les deux), « Ouvrir la carte »
// toujours, « Fermer » seulement sur une carte bloquée et fermable.
export const tileActions = (i: TileActionsIn): TileAction[] => {
  const retry = i.blocked || i.retryable;
  const play = !retry && !i.held && !i.needsYou && !i.running && !i.reframing && i.self && ["framing", "go-sent"].includes(i.step);
  return [...(retry ? ["retry" as const] : []), ...(play ? ["play" as const] : []), "open", ...(i.closable && i.blocked ? ["close" as const] : [])];
};
