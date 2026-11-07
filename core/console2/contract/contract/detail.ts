// Copié de debussy@791c1b0 (src/gateway/contract/detail.ts), ne pas éditer ici. ÉCART LOCAL Guildery : voir LOCAL-PATCHES.md (n° 4, `proto` ; n° 5, `deliverables` ; n° 9, `exchanges` ; n° 12, `topic` ; n° 18, `timeline`).
import type { CardTestQueue } from "./card.ts";
import type { UsageView } from "./consumption.ts";
import type { CardQuestionView, DiffCommentView, PistesView, ThreadEntryView } from "./interactions.ts";
import type { PostmortemView } from "./postmortem.ts";
import type { VisualView } from "./proof.ts";

// ─── Le détail d'une carte (ADR 0004) : une ressource, pas une partie du snapshot ────────────────
// Durées en millisecondes, instants en ISO. Chaque section est optionnelle : la console affiche un onglet
// quand sa section est présente. Les durées « en cours » sont arrêtées à `at` ; la console ajoute le temps écoulé.

export type StepPassView = { enteredAt: string; leftAt?: string };

// ÉCART LOCAL Guildery (LOCAL-PATCHES.md n° 4) : un écran du prototype d'une carte, montré avant le Go (`card-proto`).
export type ProtoScreenView = { id: string; name: string; url: string; caption?: string; capturedAt: string };
export type ProtoView = { screens: ProtoScreenView[] };

// ÉCART LOCAL Guildery (LOCAL-PATCHES.md n° 5) : un livrable d'une carte (`card-deliverables`), en lecture seule. `source` : ce que sa session a
// déposé, sa note de preuve ou le rapport de l'étude ; `kind` : une image, une vidéo, ou du texte brut (.md, .txt, .log), jamais rendu en HTML.
export type DeliverableView = { id: string; name: string; kind: "image" | "video" | "text"; source: "session" | "note" | "report"; url: string; at: string };
export type DeliverablesView = { files: DeliverableView[] };

// ÉCART LOCAL Guildery (LOCAL-PATCHES.md n° 9) : le fil d'une carte orchestrée (`card-exchanges`), son journal lu en lecture seule, une entrée par
// ligne, dans l'ordre du fichier (`id` : `<at>:<rang>`). `ask.validate` : une demande de validation du changement livré.
export type ExchangeOptionView = { id: string; label: string };
export type ExchangeAnswerView = { verdict?: "go" | "later" | "reframe" | "close" | "validate" | "refuse"; question?: string; optionId?: string; text?: string; at: string };
export type ExchangeAskView = {
  id: string;
  text: string;
  context?: string;
  options: ExchangeOptionView[];
  recommendation?: { optionId: string; why: string };
  validate: boolean;
  status: "open" | "answered";
  answer?: ExchangeAnswerView;
  topic?: "conception";
};
export type ExchangeProofView = { name: string; url: string; kind: "image" | "video" | "text"; note: boolean; caption?: string; topic?: "conception" };
export type ExchangeView = {
  id: string;
  at: string;
  from: "orchestrator" | "director" | "engine" | "taskmaster";
  kind: "armed" | "say" | "frame" | "ask" | "answer" | "phase" | "proof" | "build" | "ready" | "blocked" | "note";
  say?: "update" | "plan" | "cadrage";
  text?: string;
  title?: string;
  asks?: ExchangeAskView[];
  ask?: ExchangeAskView;
  answer?: ExchangeAnswerView;
  label?: string;
  proof?: ExchangeProofView;
  // n° 9, SUP-6 : la note d'un superviseur (`from: taskmaster`, `kind: note`), un avis, jamais une réponse ni un Go.
  topic?: "flag" | "diagnosis" | "act" | "escalated";
  by?: string;
};
export type ExchangesView = { phase?: string; awaiting: boolean; validating: boolean; ready: boolean; blocked?: string; openQuestions: string[]; entries: ExchangeView[] };

// ÉCART LOCAL Guildery (LOCAL-PATCHES.md n° 18) : la chronologie d'une carte orchestrée (`timeline`), ses phases chronométrées. Durées en secondes (`*Sec`,
// `seconds`), instants en ISO UTC. Trois temps : `workSec` (les runs, sous-agents, tests), `waitSec` (l'attente du Director) et `systemSec` (le reste : pool,
// files, verrou, carte bloquée) ; ils font `totalSec`, pour la carte comme pour chaque phase. `costUsd` : celui des runs (jamais la somme des agents).
export type TimelineSignalKind = "refused" | "held" | "resume" | "long_wait" | "free_text";
export type TimelineSignalView = { kind: TimelineSignalKind; at: string; label: string; seconds?: number };
export type TimelineWaitView = { start: string; end: string; kind: "frame" | "ask"; seconds: number; open: boolean };
export type TimelineAgentView = { type: string; label: string; start?: string; end?: string; durationSec?: number; costUsd?: number; id: string; source: "journal" | "dag" };
export type TimelineAttemptView = { at: string; outcome: "ok" | "refused" | "held"; reason: string; code: number; detail: string; testsSec?: number };
export type TimelineCheckView = { at: string; label: string; ok?: boolean; durationSec?: number };
export type TimelineRunView = { n: number; id: string; start: string; end?: string; durationSec?: number; costUsd?: number; status: string; session: string };
export type TimelinePhaseView = {
  label: string; // cadrage | conception | plan | implémentation | revue | preuves | validation | atterrissage | autre (`raw` : les libellés écrits)
  start: string;
  end: string;
  open: boolean;
  durationSec: number;
  workSec: number;
  waitSec: number;
  systemSec: number;
  costUsd?: number;
  raw: string[];
  actors: string[];
  agents: TimelineAgentView[];
  lands: TimelineAttemptView[];
  checks: TimelineCheckView[];
  waits: TimelineWaitView[];
  signals: TimelineSignalView[];
};
export type TimelineView = {
  start: string;
  end: string;
  live: boolean;
  totalSec: number;
  workSec: number;
  waitSec: number;
  systemSec: number;
  costUsd?: number;
  heldSec: number;
  friction: { kind: TimelineSignalKind; count: number }[];
  frictionCount: number;
  phases: TimelinePhaseView[];
  signals: TimelineSignalView[];
  runs: TimelineRunView[];
};

export type CardStepView = {
  id: string;
  label: string;
  // done : quittée (ou carte terminée) ; now : étape courante ; planned : pas encore atteinte.
  status: "done" | "now" | "planned";
  passes: StepPassView[];
  // Temps cumulé sur tous les passages (plusieurs itérations de build s'additionnent).
  ms: number;
  // Part de ce temps passée dans une étape dont la cause d'attente est humaine (le verdict).
  humanWaitMs: number;
  waitCause?: string;
  // Durée estimée d'une étape planifiée : médiane de cette étape sur les 20 dernières cartes livrées,
  // seulement quand au moins 5 cartes l'ont traversée.
  estimatedMs?: number;
  // Tokens et coût des sessions ouvertes pendant cette étape ; absent quand aucune n'a rapporté d'usage.
  usage?: UsageView;
};


export type CardJournalKind = "framing" | "verdict" | "build" | "review" | "landing" | "session" | "incident" | "lesson" | "error" | "interaction" | "other";

export type CardJournalEntryView = {
  // Stable : `<at>:<type>:<rang parmi les événements de même date et type>`.
  id: string;
  at: string;
  step?: string;
  kind: CardJournalKind;
  // « moteur », « humain », « cadreur », ou le profil d'une session.
  who: string;
  text: string;
  // Branche, clé d'incident, lien de session ou empreinte de commit, selon l'événement.
  ref?: string;
};

export type SessionNodeView = {
  id: string;
  // orchestration : le moteur de livraison (ce n'est pas une session LLM) ; session : une session ouverte ; planned : étape à venir.
  kind: "orchestration" | "session" | "planned";
  label: string;
  profile?: string;
  // Identité stable de la session (`session.started`/`finished` `id`) ; absente des journaux d'avant la tranche 2.
  sessionId?: string;
  // Identifiant de la session côté `claude`, quand l'usage l'a rapporté.
  claudeSessionId?: string;
  usage?: UsageView;
  step?: string;
  state: "running" | "done" | "failed" | "planned";
  startedAt?: string;
  finishedAt?: string;
  durationMs?: number;
  exitCode?: number | null;
  error?: string;
  url?: string;
  // Orchestration seulement : l'issue courante de la livraison, en une phrase.
  summary?: string;
};

// Une arête est une délégation : `sent` et `returned` résument des artefacts existants (cadrage, note, tests, review, atterrissage).
export type SessionEdgeView = {
  id: string;
  from: string;
  to: string;
  planned?: boolean;
  sent: { at?: string; summary: string };
  returned?: { at?: string; summary: string };
};

// Un test en échec, extrait de la sortie de `node --test` (best-effort : bornes de 20 échecs, 2 Ko de message, 12 lignes de pile).
export type TestFailureView = { test: string; file?: string; line?: number; message?: string; expected?: string; actual?: string; stack?: string[] };

export type BuildIterationView = {
  iteration: number;
  startedAt: string;
  branch?: string;
  // Pourquoi cette itération a eu lieu (tests-failed, review-rejected, landing-refused, no-commit, dirty, rebase-conflict) ; absent à la première.
  cause?: string;
  tests?: { passed: boolean; count?: number; signature?: string; durationMs?: number; failures?: TestFailureView[] };
  // Où en est la suite de cette itération quand elle n'a pas de résultat : « queued » attend son tour dans la file des suites,
  // « timed-out » a dépassé le délai maximal (DEBUSSY_TEST_TIMEOUT_MS) et a été tuée.
  testState?: "queued" | "timed-out";
  review?: { status: "running" | "approved" | "rejected"; startedAt?: string; at?: string; reasons?: string };
};

export type LandingAttemptView = {
  at: string;
  outcome: "succeeded" | "refused" | "reverted";
  branch?: string;
  reason?: string;
  tests?: number;
  before?: number;
  after?: number;
  from?: string;
  to?: string;
  revert?: string;
};

export type DeliveryDetailView = {
  goAt?: string;
  iterations: BuildIterationView[];
  landings: LandingAttemptView[];
  stopped?: { at: string; reason: string };
};

// Le diff d'une carte, calculé à la demande par le cœur (jamais journalisé) et borné
// (200 Ko, 60 fichiers, 2000 lignes par fichier ; `truncated` quand une borne a coupé).
export type DiffLineView = { t: "ctx" | "add" | "del"; text: string };
export type DiffFileView = { path: string; status: "modified" | "added" | "deleted" | "renamed"; added: number; removed: number; hunks: { header: string; lines: DiffLineView[] }[] };
export type DiffView = {
  // branch : carte en cours (`main...improve/<tâche>`) ; landed : plage `from..to` de l'atterrissage.
  source: "branch" | "landed";
  ref: string;
  files: DiffFileView[];
  truncated?: boolean;
};

// Métrique déterministe, fonction pure du journal. `reference` : médiane des 20 dernières cartes livrées (≥ 5 cartes).
export type MetricView = {
  id: string;
  label: string;
  value: number;
  unit?: string;
  reference?: number;
  // lower : plus petit est mieux ; higher : plus grand est mieux.
  direction: "lower" | "higher";
  // Sans référence : « ok ». lower : warn au-delà de 1,5 × la référence, bad au-delà de 3 × ; higher : warn sous référence ÷ 1,5, bad sous référence ÷ 3.
  state: "ok" | "warn" | "bad";
  note?: string;
};

export type CardDetailView = {
  task: string;
  // Empreinte du contenu, identique à `CardView.rev`.
  rev: string;
  // Instant du calcul : borne des durées en cours.
  at?: string;
  description?: string;
  // Du go à `landing.succeeded` de cette carte ; absent tant qu'elle n'est pas livrée.
  deliveryMs?: number;
  steps?: CardStepView[];
  journal?: CardJournalEntryView[];
  sessions?: { nodes: SessionNodeView[]; edges: SessionEdgeView[] };
  delivery?: DeliveryDetailView;
  // Tokens et coût : total de la carte et par nœud de session (clé = `SessionNodeView.id`).
  usage?: { total: UsageView; bySession: Record<string, UsageView> };
  diff?: DiffView;
  metrics?: MetricView[];
  questions?: CardQuestionView[];
  pistes?: PistesView;
  comments?: DiffCommentView[];
  thread?: ThreadEntryView[];
  // Les preuves visuelles (`card-visual`) : présentes seulement quand une capture existe.
  visual?: VisualView;
  // ÉCART LOCAL Guildery (LOCAL-PATCHES.md n° 4) : le prototype (`card-proto`), présent seulement quand un écran est déposé.
  proto?: ProtoView;
  // ÉCART LOCAL Guildery (LOCAL-PATCHES.md n° 5) : les livrables (`card-deliverables`), présents seulement quand la carte en a.
  deliverables?: DeliverablesView;
  // ÉCART LOCAL Guildery (LOCAL-PATCHES.md n° 9) : le fil d'une carte orchestrée (`card-exchanges`), présent seulement pour elle.
  exchanges?: ExchangesView;
  // ÉCART LOCAL Guildery (LOCAL-PATCHES.md n° 18) : la chronologie d'une carte orchestrée (durées par phase), présente seulement pour elle.
  timeline?: TimelineView;
  // Le post-mortem (`card-postmortem`) : présent pour toute carte livrée.
  postmortem?: PostmortemView;
  // L'état de la file de tests, identique à `CardView.testQueue`.
  testQueue?: CardTestQueue;
};
