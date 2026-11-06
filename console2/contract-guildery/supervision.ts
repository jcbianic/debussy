// La supervision des cartes orchestrées (SUP-12, extension Guildery) : ce que la passerelle sert sur `GET /api/supervision`
// (console2/gateway/guildery_gateway/supervision.py, modèles de models.py, gardés égaux par test_supervision_view.py).
// Des instants seulement (ISO UTC « Z ») : la console calcule les âges de `at`, la réponse ne change pas d'une minute à l'autre.

export type SupervisionMode = "off" | "dry" | "on";   // SUP_WAKE : off, personne n'est réveillé ; dry, le tick dit qui il réveillerait
// absent : son prompt (operating/prompts/boardmaster.md) manque ; off : SUP_BM=off, personne ne le réveille (un réveil en cours reste « running »).
export type BoardMasterState = "absent" | "off" | "idle" | "running" | "down";

// Un épisode ouvert d'une carte (runtime/supervision/cards/<id>.json) : il deviendra un incident à sa fermeture.
export type SupervisionEpisodeView = {
  id: string;
  cause: string;
  since?: string;
  step: string;
  detail?: string;
};

// La dernière note d'un task-master au journal de la carte (SUP-16) : son diagnostic, son escalade.
export type SupervisionNoteView = {
  at: string;
  topic: string;              // flag | diagnosis | act | escalated
  by: string;                 // l'instance qui l'a signée
  text: string;
};

export type SupervisionSlotView = {
  card: string;
  assignedAt: string;
  endedAt?: string;
  outcome?: "landed" | "close" | "reassigned";
  cardClass?: string;         // la classe de la carte, slot vivant seulement
  classSince?: string;
  episodes: SupervisionEpisodeView[];
  lastNote?: SupervisionNoteView;
};

export type SupervisionWakeView = {
  run: string;
  at?: string;
  reason: string;
  status: string;             // running | done | failed | stopped | lost | unknown
  wakesToday: number;
};

export type SupervisionMemoView = {
  text: string;               // un extrait
  at: string;
};

// Un message du fil d'un superviseur : reçu (pending : pas encore lu par un réveil ; read : lu) ou sa réponse (reply).
export type SupervisionMessageView = {
  at: string;
  from: string;               // director | tick | boardmaster | tm-… ; pour une réponse, le superviseur
  text: string;
  state: "pending" | "read" | "reply";
};

export type SupervisionInstanceView = {
  id: string;                 // tm-<board>-<n>
  board: string;
  createdAt: string;
  retiredAt?: string;
  failures: number;           // réveils ratés de suite
  lastFailureAt?: string;
  down: boolean;              // vivante et 2 réveils ratés de suite : « supervision en panne »
  slots: SupervisionSlotView[];
  wake?: SupervisionWakeView;
  memo?: SupervisionMemoView;
  threads: SupervisionMessageView[];
};

export type SupervisionCostView = {
  family: string;             // tm-<board> | boardmaster
  spentUsd: number;           // le jour de Paris
  capUsd: number;
};

export type BoardMasterReportView = {
  text: string;
  at?: string;
};

export type SupervisionToldView = {
  at: string;
  text: string;
};

export type BoardMasterView = {
  state: BoardMasterState;
  mode: SupervisionMode;      // SUP_BM : off, personne ne le réveille ; dry, le tick dit quand il le réveillerait ; on
  failures: number;
  report?: BoardMasterReportView;
  tellDirector: SupervisionToldView[];   // ce qu'il a dit au Directeur, le plus récent d'abord
  memo?: SupervisionMemoView;
  threads: SupervisionMessageView[];
};

export type SupervisionAsideView = {
  at: string;
  by: string;
  card: string;
  q: string;
  a: string;
  costUsd?: number;
};

export type SupervisionView = {
  at: string;
  mode: SupervisionMode;
  paused?: "NO_IMPROVE" | "PAUSE";
  down: string[];             // les superviseurs en panne : tm-…, puis boardmaster
  costs: SupervisionCostView[];
  instances: SupervisionInstanceView[];
  boardMaster: BoardMasterView;
  asides: SupervisionAsideView[];   // les questions de côté, la plus récente d'abord, 20 au plus
  custodyFaults?: string[];   // les fichiers de runtime/supervision/tm/ illisibles : mis de côté, jamais réparés par le tick
};

// ── GET /api/supervision/instances/{id} (SUP-16) : le détail d'un superviseur, lu seulement quand sa fiche est ouverte ──
// 400 : un id qui n'est pas celui d'un superviseur (tm-<board>-<n> | boardmaster) ; 404 : un task-master que le registre ne connaît pas.
export type SupervisorActionView = {
  at: string;
  verb: string;
  card?: string;
  run?: string;
  episode?: string;
  costUsd?: number;
  result: string;             // ok … | pending | failed: … | refused: <pourquoi>
};

export type SupervisorWakeRecordView = {
  run: string;
  startedAt?: string;
  endedAt?: string;
  status: string;             // running | done | failed | stopped | lost
  costUsd?: number;
  reason: string;             // "" : inconnue
};

export type SupervisorNoteLineView = {
  at: string;
  card: string;
  topic: string;
  text: string;
};

export type SupervisorAsideLineView = {
  at: string;
  card: string;
  q: string;
  a: string;
  tier?: string;
  costUsd?: number;
};

export type SupervisorSpendView = {
  wakesUsd: number;
  asidesUsd: number;
};

export type SupervisorDetailView = {
  id: string;
  at: string;
  actions: SupervisorActionView[];       // ses gestes des 7 derniers jours, le plus récent d'abord, 200 au plus
  wakes: SupervisorWakeRecordView[];     // ses réveils, le plus récent d'abord
  notes: SupervisorNoteLineView[];       // les notes qu'il a signées aux journaux de ses cartes
  asides: SupervisorAsideLineView[];     // ses questions de côté
  spentToday: SupervisorSpendView;       // le jour de Paris
  postmortem?: Record<string, unknown>;  // SUP-17 le remplira
};

// ── GET /api/incidents?days&cause&card&board&instance : de simples entrées (une par épisode), listées et agrégées ──
export type IncidentRemedyView = {
  at?: string;
  by: string;                 // tick | tm-… | boardmaster | director
  act: string;
  run?: string;
};

export type IncidentView = {
  at?: string;                // écrit à la fermeture de l'épisode
  kind: "incident.card" | "incident.board" | "incident.core";
  cause: string;
  v: number;
  episode?: string;
  board?: string;
  card?: string;
  step?: string;
  detail?: string;
  since?: string;
  until?: string;
  durationS?: number;
  detectedBy?: string;
  remedies: IncidentRemedyView[];
  outcome?: "moved" | "cleared" | "director-acted" | "closed" | "superseded";
};

export type IncidentCardCountView = {
  card: string;
  n: number;
};

export type IncidentBucketView = {
  key: string;                // la cause, ou l'étape ("" : sans étape)
  n: number;
  p50S?: number;
  p90S?: number;
  remediedPct: number;
  outcomes: Record<string, number>;
  topCards: IncidentCardCountView[];
};

export type IncidentsView = {
  days: number;
  n: number;                  // tous ceux qui passent les filtres ; la liste en garde 200 au plus
  truncated?: boolean;
  list: IncidentView[];       // les plus récents d'abord
  byCause: IncidentBucketView[];
  byStep: IncidentBucketView[];
};

export const INCIDENT_CAUSES = [
  "run-silent", "run-crashed", "run-ended-early", "restarts-spent", "blocked", "budget-run", "budget-card", "held", "land-stuck",
  "director-wait", "tm-reported", "supervisor-failed", "supervisor-capped", "custody-orphan", "core-slow", "stall-restart",
] as const;
// `instance` (SUP-16) : la garde d'un task-master, les incidents de ses cartes nés pendant leur place chez lui.
export type IncidentFilter = { days?: number; cause?: string; card?: string; board?: string; instance?: string };

// ── POST /api/supervision/message {to, text} : déposé dans la boîte du superviseur, personne n'est réveillé ──
export type SupervisionMessage = { to: string; text: string };   // to : tm-<board>-<n> vivant | boardmaster ; text : 2000 caractères au plus
export type SupervisionMessageReceipt =
  | { ok: true; to: string; file: string; at: string }
  | { ok: false; error: { code: string; message: string; field?: string } };
