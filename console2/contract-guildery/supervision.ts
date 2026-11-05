// La supervision des cartes orchestrées (SUP-12, extension Guildery) : ce que la passerelle sert sur `GET /api/supervision`
// (console2/gateway/guildery_gateway/supervision.py, modèles de models.py, gardés égaux par test_supervision_view.py).
// Des instants seulement (ISO UTC « Z ») : la console calcule les âges de `at`, la réponse ne change pas d'une minute à l'autre.

export type SupervisionMode = "off" | "dry" | "on";   // SUP_WAKE : off, personne n'est réveillé ; dry, le tick dit qui il réveillerait
export type BoardMasterState = "absent" | "idle" | "running" | "down";

export type SupervisionSlotView = {
  card: string;
  assignedAt: string;
  endedAt?: string;
  outcome?: "landed" | "close" | "reassigned";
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
};

export type BoardMasterView = {
  state: BoardMasterState;    // absent : pas encore en service (SUP-13)
  failures: number;
};

export type SupervisionView = {
  at: string;
  mode: SupervisionMode;
  paused?: "NO_IMPROVE" | "PAUSE";
  down: string[];             // les superviseurs en panne : tm-…, puis boardmaster
  instances: SupervisionInstanceView[];
  boardMaster: BoardMasterView;
};
