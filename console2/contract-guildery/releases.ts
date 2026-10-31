// Extension Guildery au contrat de la passerelle : les releases du PRODUIT (Debussy n'a pas cette notion, sa « release » est une
// version de son cœur : voir GLOSSARY.md). Ce fichier n'est PAS vendu : il appartient à Guildery, à côté de `contract/` (vendu,
// debussy@791c1b0, intouchable). Il suit les mêmes règles : des types plats, des optionnels pour ce que Guildery ne sait pas dire
// (jamais simulé), `unavailable` pour nommer ce qui manque. Implémenté par console2/gateway/guildery_gateway/releases.py.
//
// Annonce : `Snapshot.features` contient « releases » quand le cache GitHub de la v1 (runtime/console-gh.json) est lisible.
// Lecture : GET /api/releases (la liste) et GET /api/release/:id (une release, ses portes en détail). Écriture : voir `ReleaseCommand`,
// pas encore servie (`capabilities` ne la nomme pas).

export const RELEASE_GATES = ["scope", "grill", "build", "review", "straighten", "ci", "notes", "ship", "publish", "postmortem"] as const;
export type ReleaseGateId = (typeof RELEASE_GATES)[number];
// Trois contrôles empilés dans une seule porte à l'écran (mise au carré, CI finale, notes) : l'ordre ci-dessus fait foi.
export type GateStatus = "done" | "active" | "you" | "bad" | "locked";
export type ReleaseType = "patch" | "minor" | "major";
// release : branche release/x.y.z ; auto : lot auto/<date> ; deps : lot de dépendances. Les lots n'ont ni cadrage, ni grill, ni notes :
// leurs portes absentes ne sont pas dans `gates`.
export type ReleaseKind = "release" | "auto" | "deps";
export type ReleaseStatus = "planned" | "running" | "shipped";

export type GateView = {
  id: ReleaseGateId; status: GateStatus;
  progress: number;           // 0..1, pour la barre
  done: number; total: number; // les deux compteurs que l'écran met en phrase (« 3/12 livrées »)
  waiting?: number;           // ce qui attend le Directeur dans cette porte
  reason?: string;            // pourquoi cette porte est dans cet état, dit par la v1 (un contrôle, une réserve)
};

export type ReleaseBudget = { usd: number; days: number };

export type ReleaseRowView = {
  id: string;                  // la version : « 1.6.0 », « auto-2026-10-26 » ; pour une planifiée, l'identifiant du plan (« p-…»)
  kind: ReleaseKind; status: ReleaseStatus;
  version: string; provisional?: boolean; // provisional : le numéro que la nature prendrait aujourd'hui, la branche n'existe pas
  branch?: string;
  type?: ReleaseType;          // la nature (bin/lib/release_steps.py nature_of) ; absente pour un lot
  title: string;               // la direction du Directeur (release-priorities.json), à défaut le jalon
  direction?: string;
  openedAt?: string; shippedAt?: string; head?: string;
  budget?: ReleaseBudget;      // du plan (operating/release-plan.json) ; absent tant que le Directeur n'en a pas fixé
  spentUsd?: number;           // le coût des sessions de la release (facts.cost_usd), pas celui des PR du produit
  order: number;               // position dans la file ; les releases fusionnées et en route sont épinglées en tête
  pinned: boolean;             // true : on ne la déplace pas (en route ou fusionnée)
  counts: { issues: number; issuesClosed: number; prs: number; prsMerged: number };
  gates: GateView[];           // vide pour une planifiée sans branche et pour une fusionnée
  waiting: number;             // total « à toi » de la release
};

export type ReleaseFeature =
  | "scope-priorities"   // un classement des priorités du périmètre : la v1 n'a qu'un texte de direction
  | "scope-estimates"    // taille et coût estimé de chaque ticket : absents de la v1
  | "budget"             // budget en $ et en jours par release : le plan (release-plan.json) le porte, vide jusqu'au premier réglage
  | "publish"            // l'étape de publication de l'image après la fusion : pas modélisée par la v1 (l'archive suppose le déploiement)
  | "incidents"          // le journal d'incidents d'une release : pas de source
  | "commands";          // les commandes d'écriture (ReleaseCommand)

export type ReleasesView = {
  rev: string; at: string;
  base?: string;                                  // la dernière version fusionnée
  next?: Partial<Record<ReleaseType, string>>;    // le numéro que chaque nature prendrait aujourd'hui (new_release_proposals)
  releases: ReleaseRowView[];
  unavailable: ReleaseFeature[];
};

// ── le détail d'une release ──

export type TicketView = { n: number; title: string; url?: string; state: "open" | "closed"; dept?: string; type?: string; priority?: string; pr?: "merged" | "open" | "none"; labels?: string[] };
export type ScopeSection = {
  direction: string; agreedAt?: string; agreed?: number[];   // les issues que le Directeur a validées (cadrage)
  added?: number[]; recheck?: number[];                       // entrées depuis la validation ; changements à revalider
  tickets: TicketView[];
};
export type GrillOption = { key: string; label: string; effect: string };
export type GrillQuestionView = {
  id: string; round: number; theme?: string; owner?: string; high: boolean;
  question: string; context?: string; approach?: string; options: GrillOption[];
  recommendation?: { key: string; text: string };
  refs?: number[];
  answer?: { key: string; at: string; note?: string };      // « later » ne tranche pas (answer.key === "later")
  thread: { from: string; at: string; text: string }[];       // le fil : ce que le griller et Product ont répondu
  settled: boolean;
};
export type GrillSection = { open: boolean; waived?: boolean; reason?: string; unanswered: string[]; questions: GrillQuestionView[] };

export type FindingVerdict = "fix" | "issue" | "accept";      // les mêmes que la v1 (bin/console, /api/review/answer)
export type FindingView = {
  id: string; round: number; dimension: string; severity: "blocker" | "major" | "minor"; title: string; detail: string;
  evidence: string[]; refs: number[]; proposal?: string; effort?: string; recommendation?: string;
  answer?: { verdict: FindingVerdict; at: string; note?: string };
};
export type ReviewSection = {
  verdict?: "ready" | "fix-first" | string; summary?: string; stale: boolean; preview: boolean;
  dimensions: { id: string; verdict: string; summary: string }[];
  findings: FindingView[];
  debt?: { added: string[]; removed: string[] }; metrics?: string[];
};

export type CheckLevel = "ok" | "info" | "warn" | "bad"; // « info » : un point sans conséquence sur la porte (mise au carré de la v1)
export type CheckView = { id: string; level: CheckLevel; label: string; detail?: string; nums?: number[] };
export type PullView = { n: number; title: string; url?: string; state: "draft" | "open" | "merged" | "closed"; additions?: number; deletions?: number; labels?: string[]; issues?: number[]; draft?: boolean };
export type CiRunView = { sha?: string; state: "pass" | "fail" | "pending"; at?: string; label?: string };

export type ReleaseDetailView = {
  rev: string; at: string; row: ReleaseRowView;
  scope?: ScopeSection; grill?: GrillSection; build?: { pulls: PullView[]; integrated: boolean; todo: number[] };
  review?: ReviewSection; straighten?: { level: CheckLevel; checks: CheckView[] }; ci?: { runs: CiRunView[]; requested: boolean };
  notes?: CheckView[]; ship?: { ready: boolean; head?: string; checks: CheckView[] };
  postmortem?: { archivedAt?: string; written: boolean };
  facts?: { costUsd: number; sessions: number };
  unavailable: ReleaseFeature[];
};

// ── les commandes d'écriture (pas encore servies) ──
// Elles écrivent dans l'état vivant : operating/release-plan.json (Data, comme release-priorities.json) pour le plan, et les actes
// de la v1 pour le reste. Chacune sera un `kind` de POST /api/command, refusé en « unsupported » tant que `capabilities` ne la nomme pas.
export type ReleaseCommand =
  | { kind: "release-plan-order"; ids: string[] }                                             // l'ordre des releases planifiées
  | { kind: "release-plan-add"; type: ReleaseType; title: string; direction?: string }         // une release planifiée, sans branche
  | { kind: "release-plan-budget"; id: string; usd?: number; days?: number }
  | { kind: "release-direction"; id: string; text: string }                                   // = /api/priority de la v1
  | { kind: "grill-answer"; id: string; question: string; key: string; note?: string }        // = /api/grill/answer
  | { kind: "review-answer"; id: string; finding: string; verdict: FindingVerdict; note?: string } // = /api/review/answer
  | { kind: "ship-merge"; id: string };                                                       // = /api/ship/merge

// Le plan : operating/release-plan.json. Le seul fichier que cette extension crée ; la v1 ne le lit pas.
export type ReleasePlanFile = {
  order?: string[];                                       // ids dans l'ordre voulu (versions et identifiants « p-… »)
  budgets?: Record<string, ReleaseBudget>;
  planned?: { id: string; type: ReleaseType; title: string; direction?: string; createdAt: string }[];
};
