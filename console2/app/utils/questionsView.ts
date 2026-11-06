// L'onglet Questions d'une carte, tel qu'il se montre : les questions ouvertes, répondues, restées sans réponse, la question courante et ce
// qu'on peut en faire. Sans Vue, sans route, sans passerelle : l'orchestrateur (composables/useQuestionsOrchestrator) lui passe des faits,
// le présentateur (components/card/QuestionsView.vue) en affiche le résultat.
import type { AnswerInput } from "@contract";
import type { CardQuestion, QuestionOption } from "../data/types.ts";
import type { CardMode } from "./cardMode.ts";
import { batchMode, pendingAnswers, type AnswerDraft } from "./answerDraft.ts";

// Au-delà, une précision sans tour d'agent est dite en panne (l'effet du cœur est asynchrone et peut ne rien produire).
export const CLARIFY_TIMEOUT_MIN = 1.5;

export type QuestionsFacts = {
  questions: CardQuestion[];
  pos: number;                          // index demandé dans les questions ouvertes (borné ici)
  drafts: Record<string, AnswerDraft>;
  mode: CardMode;
  orchestrated: boolean;
  canAnswers: boolean;                  // le cœur accepte le lot `answers`
  canClarify: boolean;
  closed: boolean;
  framing?: { version: number; status: string };
  cardSinceMin: number;
  sending: (key: string) => boolean;    // `answer:<id>`, `clarify:<id>`, `answers`
};

export type QuestionVM = {
  q: CardQuestion;
  position: number;                     // 1-based
  total: number;
  canPrev: boolean;
  canNext: boolean;
  recommended?: QuestionOption;
  // Les autres réponses rapides, avec la touche qui les choisit (la recommandation prend « 1 »).
  others: { option: QuestionOption; key: number }[];
  draft?: AnswerDraft;
  draftLabel: string;
  drafted: boolean;
  version?: number;                     // version du cadrage qui a posé la question, dite quand il y a eu recadrage
  outdated: boolean;
  turns: NonNullable<CardQuestion["turns"]>;
  waiting: boolean;
  stalled: boolean;
  sendingAnswer: boolean;
  sendingAsk: boolean;
};

export type QuestionsVM = {
  open: CardQuestion[];
  lapsed: CardQuestion[];
  done: CardQuestion[];
  current?: QuestionVM;
  pos: number;
  mode: CardMode;
  closed: boolean;
  canClarify: boolean;
  batch: boolean;
  pending: AnswerInput[];               // les brouillons prêts à partir
  sendingBatch: boolean;
  busy: boolean;
  reframing: boolean;                   // ta réponse est plus récente que le cadrage : AIOps recadre avec elle
  framingVersion?: number;
};

const byRecentFirst = (a: CardQuestion, b: CardQuestion) => b.atMin - a.atMin;
const byAnswerOrder = (a: CardQuestion, b: CardQuestion) => (a.answer?.atMin ?? 0) - (b.answer?.atMin ?? 0);

export function presentQuestions(f: QuestionsFacts): QuestionsVM {
  const open = f.questions.filter((q) => q.status === "open").sort(byRecentFirst);
  const lapsed = f.questions.filter((q) => q.status === "lapsed");
  const done = f.questions.filter((q) => q.status === "answered").sort(byAnswerOrder);
  const pos = Math.max(0, Math.min(f.pos, open.length - 1));
  const batch = batchMode(f.orchestrated && f.canAnswers, open.length);
  const pending = pendingAnswers(f.drafts, open.map((x) => x.id));
  const drafted = new Set(pending.map((r) => r.question));
  const sendingBatch = f.sending("answers");
  const q = open[pos];

  let current: QuestionVM | undefined;
  if (q) {
    const recommended = q.recommendation ? q.options.find((o) => o.id === q.recommendation!.optionId) : undefined;
    const rest = q.options.filter((o) => o.id !== recommended?.id);
    const first = recommended ? 2 : 1;
    const draft = f.drafts[q.id];
    const version = q.asAtVersion !== undefined && (q.asAtVersion > 1 || (f.framing?.version ?? 1) > 1) ? q.asAtVersion : undefined;
    const turns = q.turns ?? [];
    const last = turns[turns.length - 1];
    const sendingAsk = f.sending(`clarify:${q.id}`);
    current = {
      q, position: pos + 1, total: open.length, canPrev: pos > 0, canNext: pos < open.length - 1,
      recommended,
      others: rest.map((option, i) => ({ option, key: i + first })),
      draft,
      draftLabel: draft?.text?.trim() || q.options.find((o) => o.id === draft?.optionId)?.label || "",
      drafted: drafted.has(q.id),
      version,
      outdated: version !== undefined && f.framing !== undefined && version < f.framing.version,
      turns,
      // En attente de l'agent : le dernier tour est le nôtre (état du cœur, il survit à un rechargement), ou la demande part.
      waiting: sendingAsk || last?.from === "human",
      stalled: f.mode.clarifyIsAsync && !sendingAsk && last?.from === "human" && last.atMin >= CLARIFY_TIMEOUT_MIN,
      sendingAnswer: f.sending(`answer:${q.id}`),
      sendingAsk,
    };
  }
  return {
    open, lapsed, done, current, pos, mode: f.mode, closed: f.closed, canClarify: f.canClarify, batch, pending, sendingBatch,
    busy: !!current?.sendingAnswer || sendingBatch,
    reframing: f.mode.answerReframes && f.framing?.status === "adjusting" && done.some((x) => (x.answer?.atMin ?? Infinity) <= f.cardSinceMin),
    framingVersion: f.framing?.version,
  };
}

// La touche 1-9 choisit la réponse de ce rang (la recommandation d'abord) ; rien si elle n'existe pas.
export function optionForKey(vm: QuestionsVM, key: number): QuestionOption | undefined {
  const c = vm.current;
  if (!c) return undefined;
  return key === 1 && c.recommended ? c.recommended : c.others.find((x) => x.key === key)?.option;
}

// Après un choix en lot, la question suivante sans brouillon (en reprenant par le début) ; rien s'il n'en reste pas.
export function nextUndrafted(openIds: string[], pos: number, drafted: ReadonlySet<string>): number | undefined {
  const n = openIds.length;
  for (let k = 1; k < n; k++) {
    const i = (pos + k) % n;
    if (!drafted.has(openIds[i]!)) return i;
  }
  return undefined;
}

// Le texte de la réponse donnée à une question : la réponse libre, sinon le libellé de l'option choisie.
export const answerLabel = (x: CardQuestion): string => x.answer?.text ?? x.options.find((o) => o.id === x.answer?.optionId)?.label ?? "";
