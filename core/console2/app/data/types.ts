import type { CardTestQueue, DeliveryDetailView, ExchangesView, TimelineView, DiffLineView, FollowupKind, MetricView, PostmortemOutcome, ProofVariantView, QuestionOptionView } from "@contract";
export type Context = string;
export type StepId = "framing" | "awaiting-verdict" | "building" | "review" | "landing" | "delivered" | "rejected" | "closed";
export type Step = { id: StepId; label: string; hint: string };

export type Framing = {
  version: number;
  status: "awaiting-verdict" | "adjusting" | "validated" | "rejected";
  fields: {
    title: string; trigger: string; problem: string; evidence: string; change: string;
    scope: string; outOfScope: string; expectedEffect: string; risk: string; notUnderstood?: string;
  };
};

export type SessionState = "running" | "waiting-human" | "done" | "failed" | "queued" | "paused" | "stopped";
// Ce que fait une session : cadrage d'une carte, production (build), review, run d'orchestration d'une tâche,
// discussion avec un agent, run du moteur (tâche de fond du cœur).
export type Activity = "cadrage" | "production" | "review" | "orchestration" | "discussion" | "moteur";
export type Model = "opus" | "sonnet" | "haiku";
// Pourquoi une session attend en file : plafond de sessions, pression machine, quota, plafond d'un groupe.
export type QueueReason = "ceiling" | "pressure" | "quota" | "group";
export type Session = {
  context: Context; id: string; task: string; agent: string; profile: "lecture" | "cadrage" | "build" | "review";
  state: SessionState; startedMin: number; cost: number; budget: number; turns: number; maxTurns: number;
  where: "local" | "cloud"; branch?: string;
  activity: Activity; model: Model;
  // Milliers de tokens consommés : sert à répartir la part de quota de la fenêtre de 5 h.
  tokens: number;
  // Minutes sans activité (session active seulement) ; queueReason : seulement si state === "queued".
  idleMin?: number; queueReason?: QueueReason;
};

export type FailCause = "rate-limit" | "timeout" | "tool" | "context" | "permission" | "cancelled" | "turns";
// Une session passée (historique de consommation). day : 0 = aujourd'hui ; arrivalMin : minute du jour où elle a été demandée.
export type HistSession = {
  day: number; arrivalMin: number; context: Context; task: string | null; activity: Activity; model: Model;
  where: "local" | "cloud"; durMin: number; waitMin: number; ok: boolean; cause?: FailCause;
  cost: number; quota: number; turns: number; maxTurns: number;
};

// Une ligne d'historique, large : celle que fournit le cœur (`/api/consumption`) où « inconnu » est une valeur, où le coût, l'attente et
// le quota peuvent manquer (jamais 0 à la place), où la cause est la chaîne du cœur, et où une session arrêtée n'est pas un échec.
// `HistSession` (données simulées) lui est assignable.
export type HistRow = {
  day: number; arrivalMin: number; context: Context; task: string | null;
  activity: Activity | "inconnu"; model: string; where: "local" | "cloud" | "inconnu";
  durMin: number; waitMin?: number; ok: boolean; stopped?: boolean; cause?: string;
  cost?: number; quota?: number; turns?: number; maxTurns?: number;
};

// Ce qu'une carte orchestrée attend du Director (patch n° 16) : `overdue` quand elle attend depuis 30 min alors qu'il est à la console.
export type WaitingDirector = { since: string; item: string; gesture: "answer" | "go" | "validate"; cta: string; overdue?: true };

export type Card = {
  context: Context; theme?: string; task: string; step: StepId; sinceMin: number; title: string; trigger: string;
  framing?: Framing; session?: string; where?: "local" | "cloud"; pr?: { n: number; state: "draft" | "open" | "merged" | "closed"; checks: "pass" | "fail" | "pending" };
  blocker?: string; unread?: number; deliveryMin?: number; description?: string;
  totalMin?: number; costUsd?: number; // cumul de la carte (`CardView.total`, patch n° 19) : minutes depuis le premier travail jusqu'à la fin (ou maintenant), et coût des sessions
  blocked?: { kind: "delivery" | "framing"; reason: string; at: string; pool?: { running: number; max: number } }; // bloquée jusqu'à une action humaine : relançable (commande retry)
  stopped?: { reason: string; at?: string }; // livraison arrêtée : du snapshot du cœur (`CardView.stopped`), ou de la démo mock
  unpublished?: true;         // livrée (PR fusionnée), mais le commit de fusion n'est pas encore dans le cœur en marche
  publishPr?: { url: string }; // la PR de la carte (ADR 0011), dès qu'elle est ouverte
  landing?: { phase: "queued" | "running"; since: string }; // bin/land en file ou en cours pour la carte (`CardView.landing`) : pas une session
  scopeWait?: { session: string; since: string; text: string }; // le périmètre du builder qui attend ton verdict (`CardView.scopeWait`)
  orchestrated?: { phase?: string; why: string; who: string; awaiting?: true; validating?: true; agents?: number; held?: true; parent?: string; children?: string[] }; // une carte orchestrée : sa phase, ce que le moteur dit d'elle (`CardView.orchestrated`, patch n° 10)
  waitingDirector?: WaitingDirector; // elle attend le Director : depuis quand, quel geste, la phrase du bouton (`CardView.waitingDirector`, patch n° 16, SUP-5)
  testQueue?: CardTestQueue;  // sa suite de tests attend son tour ou s'exécute (`CardView.testQueue`)
  awaitingMerge?: true;       // à l'atterrissage, la PR attend une fusion humaine (fusion automatique désactivée)
  rev?: string;               // empreinte du contenu : le détail se recharge quand elle change
};

export type Message = {
  id: string; from: "human" | "agent" | "system"; author: string; atMin: number; text: string;
  kind?: "text" | "verdict" | "intervention" | "tool" | "event"; tool?: { name: string; arg: string; result?: string };
  // Fil réel d'une tâche (cœur) : nature de l'entrée, et itération de build qui l'a lue.
  label?: string; consumedIteration?: number;
};
export type Thread = {
  context: Context; id: string; title: string; kind: "card" | "session" | "direct"; ref?: string; agent: string;
  state: "active" | "waiting-you" | "idle"; unread: number; lastMin: number; messages: Message[];
};

export type Incident = { id: string; sev: "bas" | "moyen" | "haut"; text: string; atMin: number; open: boolean };
export type Release = { id: string; at: string; state: "active" | "standby" | "building" | "failed"; commit: string; note: string; port?: number };

// ─── Fiche d'une carte : détail simulé (voir app/data/detail.ts) ──────────────────────────────
export type Tokens = { in: number; out: number; cache: number };

// Une étape du workflow, avec ses chiffres. « planned » = pas encore atteinte (durée estimée).
export type StepMetric = {
  step: StepId; status: "done" | "now" | "planned";
  min: number;                // temps passé dans l'étape (estimé si planned)
  humanWaitMin: number;       // part de ce temps passée à attendre l'humain
  tokens: Tokens; cost: number; sessions: number;
};

export type QuestionOption = QuestionOptionView; // identique au contrat
export type CardQuestion = {
  id: string; from: string;   // id de session qui pose la question
  step: StepId; atMin: number; // il y a N minutes
  text: string; context?: string;
  options: QuestionOption[];  // réponses rapides, un clic
  status: "open" | "answered" | "lapsed"; // lapsed : restée sans réponse sur une carte close (cœur seulement)
  answer?: { optionId?: string; text?: string; atMin: number };
  recommendation?: { optionId: string; why: string };      // ce que l'agent recommande, et pourquoi (une phrase)
  turns?: { from: "human" | "agent"; text: string; atMin: number }[]; // demandes de précision et réponses, dans l'ordre
  followups?: string[];       // réponses d'agent simulées, une par demande de précision, dans l'ordre
  asAtVersion?: number;       // cœur : version du cadrage qui a posé la question
};

export type DiffLine = DiffLineView; // identique au contrat
export type DiffFile = { path: string; status: "modified" | "added" | "deleted" | "renamed"; add: number; del: number; hunks: { header: string; lines: DiffLine[] }[] };
export type Diff = { source: string; label: string; proposed: boolean; files: DiffFile[]; truncated?: boolean }; // proposed = diff du cadrage, pas encore appliqué

export type TestResult = { id: string; suite: string; title: string; status: "pass" | "fail" | "pending" | "skipped"; durationMs?: number; detail?: string };
export type Capture = { id: string; kind: "problem" | "result"; title: string; caption: string; lines: string[]; ref?: string }; // lines = sortie de terminal rendue par le composant
export type JournalRef = { id: string; at: string; text: string };
export type Evidence = { tests: TestResult[]; captures: Capture[]; journal: JournalRef[] };

// Graphe des sessions. Une arête = une délégation : ce que le parent envoie, ce que l'enfant renvoie.
export type GraphNode = {
  id: string; role: "orchestrator" | "cadrage" | "plan" | "build" | "review" | "landing";
  label: string; agent: string; sessionId?: string; step: StepId;
  state: SessionState | "planned"; startedMin?: number; durationMin?: number;
  tokens?: Tokens; cost?: number; turns?: number;
  col: number;                // colonne (0 = orchestrateur), ordre de lecture gauche → droite
  // Un nœud-groupe regroupe des sessions consécutives de même rôle et même étape (itérations de build) : `members` les garde dans l'ordre,
  // `memberEdges` leurs délégations. Les chiffres du groupe sont les cumuls de ses membres.
  members?: GraphNode[]; memberEdges?: GraphEdge[];
};
export type GraphEdge = {
  id: string; from: string; to: string; planned?: boolean;
  sent: { atMin?: number; summary: string; payload?: string };
  returned?: { atMin?: number; summary: string; payload?: string };
};

export type JournalEvent = { id: string; atMin: number; step: StepId; who: string; kind: "step" | "session" | "verdict" | "question" | "pr" | "message"; text: string; ref?: string };

// Post-mortem (atterrissage / livré) : proposition à valider. Effet attendu contre effet observé, délai contre cible, suites.
export type Postmortem = {
  outcome: "atteint" | "partiel" | "manqué";
  deliveryMin: number; targetMin: number; cost: number;
  expected: string; observed: string;      // l'effet attendu du cadrage, et ce qu'on constate
  wentWell: string[]; toImprove: string[];
  followups: { id: string; title: string; kind: "carte" | "issue" }[];
};

// Post-mortem du cœur (ADR 0005, 0007) : « à écrire » (seul le déterministe) ou « écrit » par un humain ; le dernier enregistrement fait foi.
export type PostmortemDisplay = {
  status: "à écrire" | "écrit";
  expected?: string;
  deliveryMin?: number; targetMin?: number; costUsd?: number;
  outcome?: PostmortemOutcome; observed?: string;
  wentWell: string[]; toImprove: string[];
  followups: { title: string; kind: FollowupKind; task?: string }[];
  recordedMin?: number;                   // il y a N minutes
};

// ─── Lot 4 : pistes, runs de tests, écrans, métriques ─────────────────────────────────────────
// Écran simulé : une description déclarative rendue par <CardMockScreen> (fil de fer thémé), jamais une vraie capture.
export type Loc = { fr: string; en: string };
export type ScreenBlock = {
  t: "bar" | "title" | "text" | "banner" | "button" | "row" | "input" | "chart" | "badge" | "spacer";
  text?: Loc; value?: string; tone?: "neutral" | "ok" | "warn" | "bad" | "accent";
};
export type ScreenSpec = { id: string; name: string; blocks: ScreenBlock[] };
export type Device = "mobile" | "desktop";
export type Lang = "fr" | "en";
export type ThemeMode = "light" | "dark";

// Pistes : plusieurs façons de résoudre le problème, à explorer et à départager au cadrage.
export type Piste = {
  id: string; title: string; summary: string; pros: string[]; cons: string[];
  recommended?: boolean; session?: string; // session de prototypage qui l'a produite
  screens: ScreenSpec[];                  // peut être vide (piste sans interface)
};
export type PisteSet = { question: string; pistes: Piste[]; chosen?: string; asAtVersion?: number };

// Runs de tests : en cours (progression en direct, simulée), passés, échoués avec rapport.
export type TestFailure = { id: string; test: string; suite: string; file: string; line: number; message: string; expected?: string; actual?: string; stack: string[] };
export type TestRun = {
  id: string; label: string; commit: string; trigger: "push" | "manuel" | "review";
  state: "running" | "pass" | "fail"; outcome?: "pass" | "fail"; // outcome = issue finale d'un run en cours (simulation)
  startedMin: number; durationSec?: number;
  total: number; done: number; passed: number; failed: number; skipped: number;
  suites: { name: string; total: number; done: number; failed: number }[];
  failures: TestFailure[]; log?: string[];
};

// Preuves visuelles : écrans clés, avant/après, selon appareil, langue et thème.
export type ShotKey = {
  id: string; name: string; expected: string; // ce qu'il faut vérifier sur cet écran
  before: ScreenSpec; after: ScreenSpec;
  commit: string; capturedMin: number;        // commit qui a produit les captures
  devices: Device[]; langs: Lang[]; themes: ThemeMode[];
};
// Preuves visuelles servies par le cœur (ADR 0006) : de vraies images, jamais des fils de fer.
export type ProofFreshness = "fresh" | "stale" | "unknown";
export type ProofCommentDisplay = { id: string; device: Device; lang: Lang; theme: ThemeMode; x?: number; y?: number; text: string; atMin: number; status: "sent" | "considered"; consumedIteration?: number };
export type ProofVariantDisplay = ProofVariantView; // identique au contrat
export type ProofKeyDisplay = {
  id: string; name: string; expected: string; commit: string; shortCommit: string; capturedMin?: number;
  freshness: ProofFreshness;              // `unknown` : le cœur ne connaît pas la tête de la branche (jamais deviné « périmé »)
  review?: { state: "ok" | "retry"; atMin?: number; note?: string };
  comments: ProofCommentDisplay[];
  devices: Device[]; langs: Lang[]; themes: ThemeMode[];
  variants: ProofVariantDisplay[];
};
export type ProofsDisplay = { head?: string; shortHead?: string; keys: ProofKeyDisplay[] };
export type VisualEvidence = { head: string; keys: ShotKey[] }; // head = commit actuel de la branche ; clé périmée si key.commit !== head

// Métriques de qualité déterministes (calculées sur le diff, jamais estimées par un agent).
export type Metric = MetricView; // identique au contrat

// Commentaires sur un artefact (piste ou écran), comme sur le diff.
export type ArtifactComment = { id: string; scope: "piste" | "screen"; target: string; text: string; atMin: number; status: "draft" | "sent" };

export type CardDetail = {
  task: string; description: string;      // description : une ou deux phrases, droit au but
  reduced?: true;                         // fiche réduite : seul ce que le snapshot fournit (pas de durées, tokens, coûts)
  core?: {                                // détail réel servi par le cœur (ADR 0004) : absent en démo mock
    journal: boolean; sessions: boolean;
    delivery?: DeliveryDetailView;        // itérations de build, review, atterrissage, arrêt
    deliveryMin?: number;                 // délai de livraison de la carte (du go à l'atterrissage)
    postmortem?: PostmortemDisplay;       // présent pour toute carte livrée (`card-postmortem`)
    exchanges?: ExchangesView;            // le fil d'une carte orchestrée (`card-exchanges`) ; absent pour toute autre
    timeline?: TimelineView;              // la chronologie d'une carte orchestrée (phases, travail / attente du Directeur / système) ; absente pour toute autre : le Journal garde sa liste
  };
  steps: StepMetric[];                    // toutes les étapes du flux, dans l'ordre (hors « rejected »)
  questions: CardQuestion[];
  diff?: Diff; evidence: Evidence;
  graph: { nodes: GraphNode[]; edges: GraphEdge[] };
  journal: JournalEvent[];                // plus récent d'abord
  comments?: DiffComment[];               // retours du cœur (journalisés) ; absent en démo mock
  thread?: Message[];                     // fil de la tâche du cœur ; absent en démo mock
  pistes?: PisteSet; runs: TestRun[]; visual?: VisualEvidence; proofs?: ProofsDisplay; metrics?: Metric[];
  postmortem?: Postmortem;                // seulement pour une carte en atterrissage ou livrée
};

// Retours sur le diff : un commentaire ancré sur une ligne (fichier, hunk, ligne dans le hunk).
// draft : brouillon local ; sent : envoyé au cœur ; considered : lu par une itération de build (cœur seulement).
export type DiffComment = { id: string; file: string; hunk: number; line: number; text: string; atMin: number; status: "draft" | "sent" | "considered"; consumedIteration?: number };
