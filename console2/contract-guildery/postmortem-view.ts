// Les post-mortems des superviseurs vus par la console (SUP-16, l'onglet Post-mortem de la fiche d'un superviseur sur le board), écrits
// d'après le contrat de SUP-17 (scratchpad plan-sup17.md, « Schemas ») : GET /api/postmortems?kind&instance&cause&since (la liste) et
// GET /api/postmortems/{id} (le rapport : son JSON et son markdown). Tant que le cœur ne les sert pas, ces routes répondent 404 et
// l'onglet le dit. Ce fichier est celui de la console ; contract-guildery/postmortems.ts (SUP-17) est celui de la passerelle : à
// réconcilier quand les deux sont dans main.

export type PostmortemKind = "tm" | "bm";
// facts : les faits écrits par le tick, le jugement attendu ; judged : jugé par le superviseur ; facts-only : scellé sans jugement.
export type PostmortemStatus = "facts" | "judged" | "facts-only";

// Une ligne de la liste.
export type PostmortemSummaryView = {
  id: string;                 // tm-self-3 | bm-1
  kind: PostmortemKind;
  instance?: string;          // un rapport de task-master : son instance
  status: PostmortemStatus;
  retiredAt?: string;
  factsAt?: string;
  sealedAt?: string;
  covers?: string[];          // une synthèse du Board Master : les rapports qu'elle couvre, dans l'ordre de leur scellement
};

export type PostmortemsView = { list: PostmortemSummaryView[] };
export type PostmortemQuery = { kind?: PostmortemKind; instance?: string; cause?: string; since?: string };

// ── Le rapport, tel que SUP-17 l'écrit (memory/log/supervision/postmortems/<id>.json, clés snake_case) ──
export type PostmortemSlot = {
  card: string;
  go_at?: string | null;
  assigned_at: string;
  ended_at?: string | null;
  outcome?: string | null;    // landed | close | reassigned
  lead_h?: number | null;
  episodes: string[];
  director_wait_min?: number | null;
};

export type PostmortemFinding = { id: string; kind: "worked" | "worked_less"; rule: string; text: string; evidence: string[] };
export type PostmortemSuggestion = { text: string; cause: string; evidence: string[]; expected_effect?: string };

export type PostmortemJudgment = {
  by?: string;
  run?: string;
  worked: string[];
  worked_less: string[];
  lessons: string[];
  suggestions: PostmortemSuggestion[];
};

export type PostmortemMetrics = {
  cards?: number;
  landed?: number;
  closed?: number;
  reassigned?: number;
  lead_h_p50?: number | null;
  lead_h_max?: number | null;
  episodes?: number;
  by_cause?: Record<string, number>;
  remedied_pct?: number | null;
  acts?: Record<string, number>;
  refused?: { n: number; top?: unknown };
  asides?: { n: number; usd: number };
  wakes?: { n: number; failed: number; usd: number };
  director_wait_min?: { n: number; p50?: number | null; max?: number | null };
};

export type TmPostmortemReport = {
  v: number;
  kind: "tm";
  id: string;
  instance: string;
  board: string;
  capacity: number;
  created_at: string;
  retired_at: string;
  status: PostmortemStatus;
  facts_at: string;
  judged_at?: string | null;
  sealed_at?: string | null;
  slots: PostmortemSlot[];
  metrics: PostmortemMetrics;
  findings: PostmortemFinding[];
  judgment: PostmortemJudgment | null;
};

export type BmPostmortemReport = {
  v: number;
  kind: "bm";
  id: string;
  covers: string[];
  period?: unknown;
  status: PostmortemStatus;
  metrics: PostmortemMetrics;
  recurring: { rule?: string; cause?: string; n: number; instances: string[] }[];
  suggestions: (PostmortemSuggestion & { from?: string[]; covered_by?: string | null })[];
  judgment: (PostmortemJudgment & { proposals_review?: { card: string; text: string }[] }) | null;
};

export type PostmortemDetailView = { id: string; report: TmPostmortemReport | BmPostmortemReport; md: string };
