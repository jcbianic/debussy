// Copié de debussy@791c1b0 (src/gateway/contract/interactions.ts), ne pas éditer ici.
// ─── Interactions humaines (ADR 0005) : consultatives, jamais bloquantes ──────────────────────────
// Durées en ms et instants en ISO, comme le reste du détail. Chaque section n'existe que si ses données existent.

// `origin: "discussion"` : option proposée par l'agent dans un tour, absente du cadrage.
export type QuestionOptionView = { id: string; label: string; hint?: string; origin?: "discussion" };
export type QuestionTurnView = { from: "humain" | "agent"; text: string; at: string };

// Une question du dernier cadrage proposé. `open` : sans réponse ; un go reste possible, la recommandation fait foi.
export type CardQuestionView = {
  id: string;
  text: string;
  context?: string;
  options: QuestionOptionView[];
  recommendation: { optionId: string; why: string };
  status: "open" | "answered";
  answer?: { optionId?: string; text?: string; at: string };
  // Demandes de précision et réponses de l'agent, dans l'ordre.
  turns?: QuestionTurnView[];
  // Version du cadrage qui a posé la question.
  asAtVersion: number;
};

export type PisteView = { id: string; title: string; summary: string; pros: string[]; cons: string[]; recommended?: boolean };
export type PistesView = { question: string; pistes: PisteView[]; chosen?: string; asAtVersion: number };

// Un retour sur le diff. `considered` : lu par le moteur (itération `consumedIteration`) ou retenu comme leçon à l'atterrissage.
export type DiffCommentView = {
  id: string;
  file: string;
  hunk: number;
  line: number;
  text: string;
  at: string;
  status: "sent" | "considered";
  consumedIteration?: number;
};

export type ThreadEntryView = {
  id: string;
  at: string;
  from: "humain" | "agent" | "moteur";
  kind: "message" | "comment" | "answer" | "turn" | "piste" | "verdict" | "system";
  text: string;
  // Messages et retours seulement : l'itération de build qui les a lus.
  consumedIteration?: number;
};
