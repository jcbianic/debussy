// Les post-mortems (SUP-17, extension Guildery) : ce que la passerelle sert sur `GET /api/postmortems?kind&instance&cause&since` et
// `GET /api/postmortems/{id}` (console2/gateway/guildery_gateway/postmortems.py, ses modèles gardés égaux par test_postmortems_view.py).
// Un rapport par instance de task-master retirée (ses créneaux tous finis) et un rapport du Board Master tous les SUP_PM_EVERY_TM
// rapports scellés ; gardés pour toujours, en lecture seule. Des instants seulement (ISO UTC « Z »).

export type PostmortemKind = "tm" | "bm";
// facts : les faits du tick, un jugement peut venir ; judged : jugé et scellé ; facts-only : scellé sans jugement (la console le marque).
export type PostmortemStatus = "facts" | "judged" | "facts-only";

export type PostmortemSummaryView = {
  id: string;                 // tm-<board>-<n> ou bm-<n>
  kind: PostmortemKind;
  status: PostmortemStatus;
  instance?: string;          // un rapport de task-master : son instance
  covers?: string[];          // un rapport du Board Master : les rapports couverts, dans l'ordre de leur scellé
  factsAt?: string;
  judgedAt?: string;
  sealedAt?: string;
  periodFrom?: string;
  periodTo?: string;
  cards: number;
  landed: number;
  episodes: number;
  causes: string[];           // les causes d'incident de la période (INCIDENT_CAUSES)
  outcomes: string[];         // les issues des créneaux : landed, close, reassigned
  findings: number;           // les constats calculés par règle
  judged: boolean;            // un jugement de modèle est là
};

// Les filtres de la liste (chacun optionnel ; un filtre invalide : 400 qui nomme son champ). `instance` : son rapport et les rapports du
// Board Master qui le couvrent ; `since` : un jour AAAA-MM-JJ (Paris) ou un instant ISO.
export type PostmortemQuery = { kind?: PostmortemKind; instance?: string; cause?: string; since?: string };

// GET /api/postmortems : les faits les plus récents d'abord, 200 au plus (truncated quand il y en a plus).
export type PostmortemsView = {
  n: number;
  truncated?: boolean;
  list: PostmortemSummaryView[];
};

// GET /api/postmortems/{id} : le JSON du rapport tel qu'écrit (schéma v1 de guildery.domain.postmortem) et son markdown ; 404 sinon.
export type PostmortemDetailView = {
  summary: PostmortemSummaryView;
  doc: Record<string, unknown>;
  md: string;
};
