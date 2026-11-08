// Le modèle de l'Accueil : ce qui attend l'humain, dans quel ordre, et combien. Fonctions pures : aucune horloge (l'instant est passé), aucun Nuxt.
// Un seul calcul de « à toi » : la sidebar, le board et l'Accueil passent par `needsHuman`, `inContext` et `featuredOf`.
import type { SessionRole, SessionView } from "../../contract/contract.ts";
import type { Activity, Card, Session } from "../data/types.ts";
import { ROLE_LABEL, sinceMinutes } from "./sessions.ts";
import { ACTIVITY_LABEL } from "./vocab.ts";

export type HCard = Pick<Card, "task" | "context" | "step" | "sinceMin" | "title" | "framing" | "blocked" | "deliveryMin" | "waitingDirector" | "orchestrated">;
export type WaitItem = {
  kind: "verdict" | "blocked" | "director"; task: string; context: string; title: string; waitedMin: number;
  version?: number; blocked?: NonNullable<Card["blocked"]>; waiting?: NonNullable<Card["waitingDirector"]>;
  key: string; // verdict : `task:vN` ; bloquée : `task:b:<at>` ; attend le Director : `task:d:<item>`. Change quand l'attente change.
};

const MIN = 60_000;
// Les deux étapes où l'humain tranche : le cadrage (`awaiting-verdict`) et, pour une carte ux dont la session est finie, son avant/après (`validation`, propre à Self).
export const VERDICT_STEPS = ["awaiting-verdict", "validation"];
export const toVerdict = (c: HCard) => VERDICT_STEPS.includes(c.step) && !c.blocked;

// Ce qui attend l'humain : un cadrage à trancher, une carte bloquée jusqu'à une action (relançable), une carte orchestrée qui
// attend le Director (une question, un Go, une validation : `waitingDirector`, SUP-5), ou qui attend ta réponse (`orchestrated.awaiting`).
export const needsHuman = (c: Pick<Card, "step" | "blocked" | "waitingDirector" | "orchestrated">): boolean => VERDICT_STEPS.includes(c.step) || !!c.blocked || !!c.waitingDirector || !!c.orchestrated?.awaiting;
// Ni verdict ni bloquée : une carte qui n'est à toi que parce qu'elle attend le Director (sa question, en construction). Comptée une seule fois.
const toDirector = (c: HCard) => !!c.waitingDirector && !VERDICT_STEPS.includes(c.step) && !c.blocked;
// « all » = aucun filtre ; un contexte filtre strictement (Self n'est pas ajouté d'office).
export const inContext = (c: Pick<Card, "context">, ctx: string): boolean => ctx === "all" || c.context === ctx;

// Plus ancienne attente d'abord ; à égalité, l'ordre des ids rend la liste stable d'un rendu à l'autre.
const byWait = <T extends { task: string; waitedMin: number }>(a: T, b: T) => b.waitedMin - a.waitedMin || a.task.localeCompare(b.task);

// Le plus ancien cadrage à trancher du contexte : la prochaine chose à faire. `exclude` écarte la carte déjà ouverte.
export function featuredOf(cards: HCard[], ctx: string, exclude?: string): HCard | undefined {
  return cards
    .filter((c) => toVerdict(c) && inContext(c, ctx) && c.task !== exclude)
    .sort((a, b) => b.sinceMin - a.sinceMin || a.task.localeCompare(b.task))[0];
}

// La clé d'une attente : elle change quand l'attente change (nouvelle version du cadrage, nouveau blocage). C'est ce que « nouveau » compare d'une visite à l'autre.
export const verdictKey = (c: Pick<HCard, "task" | "framing">): string => `${c.task}:v${c.framing?.version ?? 0}`;
export const blockedKey = (task: string, at: string): string => `${task}:b:${at}`;
export const directorKey = (task: string, item: string): string => `${task}:d:${item}`;
// Toutes les attentes en cours, tous contextes confondus.
export const waitKeys = (cards: HCard[]): string[] =>
  cards.filter(needsHuman).map((c) => (c.blocked ? blockedKey(c.task, c.blocked.at) : toDirector(c) ? directorKey(c.task, c.waitingDirector!.item) : verdictKey(c)));

// Depuis quand une carte bloquée attend : la date du blocage ; à défaut (date illisible), son temps dans l'étape.
const blockedMin = (c: HCard, nowMs: number) => {
  const t = Date.parse(c.blocked!.at);
  return Number.isNaN(t) ? c.sinceMin : Math.max(0, (nowMs - t) / MIN);
};

// Depuis quand une carte attend le Director : l'ouverture de sa question ; à défaut (date illisible), son temps dans l'étape.
const directorMin = (c: HCard, nowMs: number) => {
  const t = Date.parse(c.waitingDirector!.since);
  return Number.isNaN(t) ? c.sinceMin : Math.max(0, (nowMs - t) / MIN);
};

export function waitingFor(cards: HCard[], ctx: string, nowMs: number): {
  featured?: HCard; verdicts: WaitItem[]; blocked: WaitItem[]; director: WaitItem[]; elsewhere: { n: number; contexts: string[] }; calm: boolean;
} {
  const featured = featuredOf(cards, ctx);
  const here = cards.filter((c) => inContext(c, ctx));
  const verdicts: WaitItem[] = here
    .filter((c) => toVerdict(c) && c.task !== featured?.task)
    .map((c): WaitItem => ({ kind: "verdict", task: c.task, context: c.context, title: c.title, waitedMin: c.sinceMin, ...(c.framing ? { version: c.framing.version } : {}), key: verdictKey(c) }))
    .sort(byWait);
  const blocked: WaitItem[] = here
    .filter((c) => c.blocked)
    .map((c): WaitItem => ({ kind: "blocked", task: c.task, context: c.context, title: c.title, waitedMin: blockedMin(c, nowMs), blocked: c.blocked!, key: blockedKey(c.task, c.blocked!.at) }))
    .sort(byWait);
  const director: WaitItem[] = here
    .filter(toDirector)
    .map((c): WaitItem => ({ kind: "director", task: c.task, context: c.context, title: c.title, waitedMin: directorMin(c, nowMs), waiting: c.waitingDirector!, key: directorKey(c.task, c.waitingDirector!.item) }))
    .sort(byWait);
  const away = cards.filter((c) => needsHuman(c) && !inContext(c, ctx));
  return {
    ...(featured ? { featured } : {}),
    verdicts,
    blocked,
    director,
    elsewhere: { n: away.length, contexts: [...new Set(away.map((c) => c.context))].sort() },
    calm: !featured && !verdicts.length && !blocked.length && !director.length,
  };
}

// Le lien profond vers une fiche, éventuellement sur une vue (onglet) précise.
export const cardLink = (task: string, vue?: string): { path: string; query?: { vue: string } } => ({
  path: `/board/tasks/${encodeURIComponent(task)}`,
  ...(vue ? { query: { vue } } : {}),
});

// La dernière livraison du contexte (la plus récente), pour l'état calme.
export function lastDelivered(cards: HCard[], ctx: string): { task: string; title: string; deliveryMin?: number; agoMin: number } | undefined {
  const c = cards.filter((x) => x.step === "delivered" && inContext(x, ctx)).sort((a, b) => a.sinceMin - b.sinceMin || a.task.localeCompare(b.task))[0];
  return c && { task: c.task, title: c.title, ...(c.deliveryMin === undefined ? {} : { deliveryMin: c.deliveryMin }), agoMin: c.sinceMin };
}

export type HomeSession = {
  id: string; label: string; task: string; title?: string; context?: string; min: number;
  tone: "framing" | "building" | "review"; // la teinte de l'étape que la session sert, comme sur le board
};
const ROLE_TONE: Record<SessionRole, HomeSession["tone"]> = { cadrage: "framing", build: "building", review: "review", lecture: "framing", analyse: "framing", autre: "framing" };
const ACTIVITY_TONE: Record<Activity, HomeSession["tone"]> = { cadrage: "framing", production: "building", review: "review", orchestration: "framing", discussion: "framing", moteur: "framing" };

// Les sessions en cours : celles du cœur (`live`, ou null) ou celles de la démo. Titre et contexte viennent de la carte de la tâche ;
// une session sans carte (et sans contexte propre) n'apparaît qu'en « Tous ». La plus longue d'abord.
export function homeSessions(live: SessionView[] | null, demo: Session[], cards: Pick<HCard, "task" | "context" | "title">[], ctx: string, nowMs: number): HomeSession[] {
  const byTask = new Map(cards.map((c) => [c.task, c]));
  const row = (id: string, label: string, task: string, min: number, tone: HomeSession["tone"], own?: string): HomeSession | undefined => {
    const c = byTask.get(task);
    const context = c?.context ?? own;
    if (ctx !== "all" && context !== ctx) return undefined;
    return { id, label, task, ...(c ? { title: c.title } : {}), ...(context === undefined ? {} : { context }), min, tone };
  };
  const rows = [
    ...(live ?? []).filter((s) => s.state === "running").map((s) => row(s.id, ROLE_LABEL[s.role], s.task, sinceMinutes(s.startedAt, nowMs), ROLE_TONE[s.role])),
    ...demo.filter((s) => s.state === "running" || s.state === "waiting-human").map((s) => row(s.id, ACTIVITY_LABEL[s.activity], s.task, s.startedMin, ACTIVITY_TONE[s.activity], s.context)),
  ];
  return rows.filter((r): r is HomeSession => !!r).sort((a, b) => b.min - a.min || a.id.localeCompare(b.id));
}
