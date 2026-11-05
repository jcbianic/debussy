// La supervision des cartes orchestrées (SUP-12) : ce que le panneau Supervision, la page Incidents et le bandeau du board en disent.
// Fonctions pures : l'instant de maintenant est passé (les âges se calculent ici des instants servis : le cœur n'en sert aucun, sa réponse
// ne change donc pas d'une minute à l'autre). Rien ici n'agit ; un message part par useSupervision().send.
import type { BoardMasterState, BoardMasterView, IncidentFilter, SupervisionCostView, SupervisionView } from "../../contract-guildery/supervision.ts";

export const SUPERVISION_POLL_MS = 30_000;
export const INCIDENT_DAYS = 7;          // la fenêtre par défaut de GET /api/incidents
export const INCIDENT_DAYS_MAX = 90;
const MIN = 60_000;

// « à l'instant », « il y a 3 min », « il y a 2 h », « il y a 3 j » ; "" si l'instant manque ou est illisible.
export function agoOf(iso: string | undefined, nowMs: number): string {
  const t = iso ? Date.parse(iso) : Number.NaN;
  if (Number.isNaN(t)) return "";
  const min = Math.floor((nowMs - t) / MIN);
  if (min < 1) return "à l'instant";
  return `il y a ${min < 60 ? `${min} min` : min < 1440 ? `${Math.floor(min / 60)} h` : `${Math.floor(min / 1440)} j`}`;
}

// Une durée en secondes, courte : « 45 s », « 50 min », « 3 h 05 ».
export function durOf(s: number | undefined): string {
  if (s === undefined || s === null || Number.isNaN(s)) return "–";
  if (s < 60) return `${Math.round(s)} s`;
  const min = Math.round(s / 60);
  return min < 60 ? `${min} min` : `${Math.floor(min / 60)} h ${String(min % 60).padStart(2, "0")}`;
}

export const bmStateLabel = (state: BoardMasterState): string =>
  ({ absent: "sans prompt", off: "coupé", idle: "au repos", running: "réveillé", down: "en panne" })[state];

// Ce que le panneau dit du Board Master sous son badge : coupé (SUP_BM=off), en observation (dry), son prompt manquant ; null en service.
export function bmNote(bm: Pick<BoardMasterView, "state" | "mode">): string | null {
  if (bm.state === "absent") return "Son prompt (operating/prompts/boardmaster.md) manque : ce que tu lui écris attend dans sa boîte.";
  if (bm.state === "off") return "Board Master coupé (SUP_BM=off) : personne ne le réveille ; ce que tu lui écris attend dans sa boîte, non lu.";
  if (bm.mode === "dry" && bm.state !== "running") return "En observation (SUP_BM=dry) : le tick dit quand il le réveillerait, sans le réveiller ; ce que tu lui écris attend.";
  return null;
}

const who = (id: string) => (id === "boardmaster" ? "le Board Master" : id);

// Le bandeau « supervision en panne » : qui (2 réveils ratés de suite), et ce qui tient encore ; null quand personne ne l'est.
export function downBanner(view: SupervisionView | null | undefined): { ids: string[]; text: string } | null {
  const ids = view?.down ?? [];
  if (!ids.length) return null;
  const names = ids.length === 1 ? who(ids[0]!) : `${ids.slice(0, -1).map(who).join(", ")} et ${who(ids[ids.length - 1]!)}`;
  return { ids, text: `Supervision en panne : ${names} (2 réveils ratés de suite). Le tick garde ses cartes (classes, relances, incidents) ; personne ne juge à sa place.` };
}

// Ce que le compositeur dit avant l'envoi : un message ne réveille personne lui-même (le tick lit la boîte à son passage). `to` : le
// destinataire choisi ; le Board Master ne dépend que de SUP_BM, les task-masters de SUP_WAKE.
export function modeNote(view: SupervisionView | null | undefined, to?: string): string | null {
  if (!view) return null;
  if (view.paused === "NO_IMPROVE") return "Auto-amélioration en pause (operating/NO_IMPROVE) : aucun message ne part, la supervision est tenue.";
  if (view.paused === "PAUSE") return "Guildery en pause (operating/PAUSE) : ton message attendra dans la boîte, personne n'est réveillé.";
  if (to === "boardmaster") {
    if (view.boardMaster.state === "off") return "Le Board Master est coupé (SUP_BM=off) : ton message attendra dans sa boîte, non lu, tant que personne ne le rallume.";
    if (view.boardMaster.mode === "dry") return "Le Board Master est en observation (SUP_BM=dry) : le tick ne le réveille pas ; ton message attendra dans sa boîte.";
    return null;
  }
  if (view.mode === "off") return "Les réveils sont coupés (SUP_WAKE=off) : ton message attendra dans la boîte du superviseur ; personne ne le lira avant qu'ils soient rallumés.";
  if (view.mode === "dry") return "Les réveils tournent à blanc (SUP_WAKE=dry) : le tick dit qui il réveillerait, sans réveiller personne ; ton message attendra.";
  return null;
}

// À qui écrire : les task-masters vivants, puis le Board Master (même sans prompt ou coupé : le message l'attend dans sa boîte).
export function recipients(view: SupervisionView | null | undefined): { id: string; label: string }[] {
  if (!view) return [];
  const live = view.instances.filter((i) => !i.retiredAt).map((i) => ({ id: i.id, label: i.down ? `${i.id} (en panne)` : i.id }));
  const bm = view.boardMaster.state === "idle" ? "Board Master" : `Board Master (${bmStateLabel(view.boardMaster.state)})`;
  return [...live, { id: "boardmaster", label: bm }];
}

const money = (n: number) => `${Number.isInteger(n) ? String(n) : n.toFixed(2).replace(".", ",")} $`;

// Une famille de superviseurs : la dépense du jour contre son plafond.
export function costLine(c: SupervisionCostView): { label: string; text: string; pct: number; over: boolean } {
  const label = c.family === "boardmaster" ? "Board Master" : `Task-masters (${c.family.replace(/^tm-/, "")})`;
  const pct = c.capUsd > 0 ? Math.min(100, Math.round((100 * c.spentUsd) / c.capUsd)) : 0;
  return { label, text: `${money(c.spentUsd)} / ${money(c.capUsd)}`, pct, over: c.capUsd > 0 && c.spentUsd >= c.capUsd };
}

// Un filtre des incidents en chaîne de requête (les vides et la fenêtre par défaut omis), et retour depuis la requête de la page.
export function incidentsQuery(f: IncidentFilter): string {
  const p = new URLSearchParams();
  if (f.days && f.days !== INCIDENT_DAYS) p.set("days", String(f.days));
  for (const k of ["cause", "card", "board"] as const) if (f[k]) p.set(k, f[k]!);
  return p.size ? `?${p}` : "";
}

export function incidentFilterOf(q: Record<string, unknown>): IncidentFilter {
  const f: IncidentFilter = {};
  const days = typeof q.days === "string" && /^\d+$/.test(q.days) ? Number(q.days) : undefined;
  if (days && days >= 1 && days <= INCIDENT_DAYS_MAX) f.days = days;
  for (const k of ["cause", "card", "board"] as const) if (typeof q[k] === "string" && q[k]) f[k] = q[k] as string;
  return f;
}

// Les mots de la console pour les classes de cartes (guildery.domain.supervision) et les causes d'incident (guildery.domain.incidents).
const CLASS: Record<string, string> = {
  closed: "fermée", budget: "budget atteint", blocked: "bloquée", "restarts-spent": "relances épuisées", stopped: "arrêtée",
  "run-silent": "run silencieux", "land-stuck": "atterrissage coincé", "director-overdue": "t'attend (en retard)",
  "awaiting-director": "t'attend", held: "retenue", landing: "atterrit", later: "plus tard", restarting: "relancée", moving: "avance",
};
export const classLabel = (cls: string | undefined): string => (cls ? CLASS[cls] ?? cls : "–");
const CAUSE: Record<string, string> = {
  "run-silent": "run silencieux", "run-crashed": "run tombé", "run-ended-early": "run fini trop tôt", "restarts-spent": "relances épuisées",
  blocked: "bloquée", "budget-run": "budget du run", "budget-card": "budget de la carte", held: "retenue", "land-stuck": "atterrissage coincé",
  "director-wait": "attente du Directeur", "supervisor-failed": "superviseur en échec", "supervisor-capped": "superviseur plafonné",
  "custody-orphan": "carte sans garde", "core-slow": "cœur lent", "stall-restart": "relance d'une carte figée",
};
export const causeLabel = (cause: string): string => CAUSE[cause] ?? cause;
const OUTCOME: Record<string, string> = { moved: "repartie", cleared: "résolue seule", "director-acted": "par toi", closed: "fermée", superseded: "remplacée", none: "–" };
export const outcomeLabel = (o: string | undefined): string => (o ? OUTCOME[o] ?? o : "–");
// Les classes qui demandent un jugement (un réveil du task-master) : la console les met en avant.
export const ATTENTION = new Set(["budget", "blocked", "restarts-spent", "run-silent", "land-stuck", "director-overdue"]);
