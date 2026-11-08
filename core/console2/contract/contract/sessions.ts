// Copié de debussy@791c1b0 (src/gateway/contract/sessions.ts), ne pas éditer ici. ÉCART LOCAL Guildery : voir LOCAL-PATCHES.md (n° 2, fil de session).
import type { UsageView } from "./consumption.ts";

// Les sessions, en lecture seule, dérivées du journal. Pas de fil ni d'intervention en direct (`conversations` reste indisponible).
export type SessionRole = "cadrage" | "build" | "review" | "lecture" | "analyse" | "autre";
export type SessionView = {
  // Identité stable (`session.started`/`finished` `id`) ; le handle d'une session détachée pour les journaux d'avant la tranche 2.
  id: string;
  task: string;
  role: SessionRole;
  profile: string;
  state: "running" | "done" | "failed";
  // Le lieu de la session : la machine du cœur ou le nuage. `local` pour les journaux d'avant le lieu.
  where: "local" | "cloud";
  startedAt: string;
  finishedAt?: string;
  durationMs?: number;
  exitCode?: number | null;
  usage?: UsageView;
  // L'étape de la carte à l'ouverture de la session.
  stepAtStart?: string;
  error?: string;
  // Reprise par le cœur redémarré (`session.adopted`) : c'est la même session, pas une relance.
  adopted?: true;
  // L'attente avant le démarrage (pause des agents, emplacement, plafond, quota), mesurée par le cœur (`session.started`). Absente des sessions d'avant.
  queuedMs?: number;
  // Le modèle qui a coûté le plus (identifiant tel que le harnais le donne), quand `usage.models` le dit. Jamais un défaut supposé.
  model?: string;
  // Le contexte de la carte de la tâche (« self » sans contexte déclaré) ; absent pour une tâche sans carte (analyse, revue planifiée).
  context?: string;
};
export type SessionEventView = { at: string; kind: "started" | "adopted" | "finished" | "usage" | "error"; text: string };
export type SessionDetailView = SessionView & {
  slot?: "reserved" | "shared";
  url?: string;
  claudeSessionId?: string;
  events: SessionEventView[];
};

// Écart local n° 2 (LOCAL-PATCHES.md, à proposer à Debussy) : le fil d'une session, en lecture seule (`GET /api/session/<id>/thread`).
// Les dernières étapes de son transcript (200 au plus, les plus anciennes d'abord) ; `live` tant qu'elle tourne. Rien n'y écrit.
export type SessionStepView = { at?: string; kind: "prompt" | "say" | "tool" | "result" | "error"; text: string };
export type SessionThreadView = { live: boolean; steps: SessionStepView[] };
