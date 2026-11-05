// La supervision des cartes orchestrées (SUP-12, extension Guildery) : ce que la passerelle sert sur `GET /api/supervision`
// (console2/gateway/guildery_gateway/supervision.py, modèles de models.py, gardés égaux par test_supervision_view.py).
// Des instants seulement (ISO UTC « Z ») : la console calcule les âges de `at`, la réponse ne change pas d'une minute à l'autre.

export type SupervisionMode = "off" | "dry" | "on";   // SUP_WAKE : off, personne n'est réveillé ; dry, le tick dit qui il réveillerait
export type BoardMasterState = "absent" | "idle" | "running" | "down";

// Un épisode ouvert d'une carte (runtime/supervision/cards/<id>.json) : il deviendra un incident à sa fermeture.
export type SupervisionEpisodeView = {
  id: string;
  cause: string;
  since?: string;
  step: string;
  detail?: string;
};

export type SupervisionSlotView = {
  card: string;
  assignedAt: string;
  endedAt?: string;
  outcome?: "landed" | "close" | "reassigned";
  cardClass?: string;         // la classe de la carte, slot vivant seulement
  classSince?: string;
  episodes: SupervisionEpisodeView[];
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
  state: BoardMasterState;    // absent : pas encore en service (SUP-13)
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
};
