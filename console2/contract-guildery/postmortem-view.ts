// Le document d'un post-mortem (SUP-17) tel que la passerelle le rend dans `doc` de GET /api/postmortems/{id} : le JSON écrit par
// guildery.domain.postmortem (schéma v1, clés snake_case) dans memory/log/supervision/postmortems/<id>.json. Les vues de la passerelle
// (le résumé, la liste, le détail) sont dans contract-guildery/postmortems.ts, la seule source : ce fichier n'en type que `doc`, que la
// passerelle sert tel quel (`Record<string, unknown>` sur le fil). La console vérifie `v` et `kind` avant de s'en servir.
import type { PostmortemStatus } from "./postmortems.ts";

export const POSTMORTEM_SCHEMA = 1;

export type PostmortemSlot = {
  card: string;
  go_at: string | null;
  assigned_at: string;
  ended_at: string | null;
  outcome: "landed" | "close" | "reassigned" | null;
  lead_h: number | null;
  episodes: string[];         // les ids des épisodes <carte>:<cause>:<instant>
  director_wait_min: number;
};

export type PostmortemFinding = { id: string; kind: "worked" | "worked_less"; rule: string; text: string; evidence: string[] };
// Un item d'un jugement, gardé là où ses preuves tiennent (postmortem.judgment_clean) : un texte et les ids qu'il cite.
export type PostmortemItem = { text: string; evidence: string[] };
export type PostmortemSuggestion = PostmortemItem & { cause: string; expected_effect: string };

export type PostmortemJudgment = {
  by: string;
  run: string;
  worked: PostmortemItem[];
  worked_less: PostmortemItem[];
  lessons: PostmortemItem[];
  suggestions: PostmortemSuggestion[];
  proposals_review?: { card: string; text: string }[];   // une synthèse du Board Master seulement
};

export type PostmortemMetrics = {
  instances?: number;         // une synthèse : les rapports qu'elle couvre
  cards: number;
  landed: number;
  closed: number;
  reassigned: number;
  lead_h_p50: number | null;
  lead_h_max: number | null;
  episodes: number;
  by_cause: Record<string, number>;
  repeat_causes?: [string, string, number][];
  remedied_pct: number | null;
  outcomes: Record<string, number>;
  acts: Record<string, number>;
  refused: { n: number; top: [string, number] | null };
  asides: { n: number; usd: number };
  wakes: { n: number; failed: number; usd: number };
  director_wait_min: { n: number; p50: number | null; max: number | null };
  grants: number;
  retries: number;
};

export type PostmortemIndex = { causes: string[]; outcomes: string[]; period: [string | null, string | null] };

type Stamps = {
  v: number;
  id: string;
  status: PostmortemStatus;
  facts_at: string;
  judged_at: string | null;
  sealed_at: string | null;
  sealed_why?: string;        // facts-only : pourquoi il est scellé sans jugement
  dropped?: string[];         // jugé : ce que judgment_clean a écarté
  metrics: PostmortemMetrics;
  index: PostmortemIndex;
};

export type TmPostmortemReport = Stamps & {
  kind: "tm";
  instance: string;
  board: string;
  capacity: number;
  created_at: string;
  retired_at: string;
  slots: PostmortemSlot[];
  findings: PostmortemFinding[];
  judgment: PostmortemJudgment | null;
};

export type BmPostmortemReport = Stamps & {
  kind: "bm";
  covers: string[];           // les rapports couverts, dans l'ordre de leur scellé
  period: [string | null, string | null];
  recurring: { theme: string; rule: string; cause: string | null; n: number; instances: string[] }[];
  suggestions: (PostmortemSuggestion & { from: string[]; covered_by: string | null })[];
  bm: { wakes: number; failed: number; usd: number; tell_director: number; reassigns: number };
  proposals: { card: string; cause: string; episodes: number; state: "open" | "landed" | "closed" }[];
  judgment: PostmortemJudgment | null;
};

export type PostmortemReport = TmPostmortemReport | BmPostmortemReport;
