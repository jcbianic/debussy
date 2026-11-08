// Les questions d'une carte : les lire, y répondre (une à une, ou en lot sur une carte orchestrée), demander une précision, garder les brouillons de réponse.
// Deux adaptateurs : `demo` (la démo répond sur place, laisse un message au fil et un tour d'agent simulé) et `core` (une commande de la passerelle).
import type { AnswerInput as AnswerRow } from "@contract";
import type { CardDetail, CardQuestion } from "~/data/types";
import type { AnswerDraft } from "~/utils/answerDraft";
import { applyAgentReply, applyAnswer, applyClarification, type AnswerInput } from "~/utils/cardDemo";
import type { CardAct } from "./act";
import type { CardCtx } from "./context";
import type { CardTrail } from "./trail";
import { DONE, type ActionResult } from "./types";

type Gestures = {
  answer: (qid: string, a: AnswerInput) => Promise<ActionResult>;
  sendAnswers: (rows: AnswerRow[]) => Promise<ActionResult>;
  askClarification: (qid: string, text: string) => Promise<ActionResult>;
};

export function useQuestions(ctx: CardCtx, a: CardAct, trail: CardTrail) {
  const { id, card, gw, demo } = ctx;
  const overrides = useState<Record<string, CardQuestion[]>>("card-questions", () => ({}));
  // Ce que la démo a répondu se pose sur les questions de base ; un cœur n'a que les siennes.
  const questions = computed<CardQuestion[]>(() => (demo.value ? overrides.value[id.value] : undefined) ?? ctx.baseDetail.value.questions);
  const openQuestions = computed(() => questions.value.filter((q) => q.status === "open"));
  const setQuestions = (next: CardQuestion[]) => { overrides.value = { ...overrides.value, [id.value]: next }; };

  // Les choix de réponse d'une carte orchestrée, en brouillon local par carte (question → choix) : survit à un changement d'onglet, pas à un rechargement.
  const draftState = useState<Record<string, Record<string, AnswerDraft>>>("card-answer-drafts", () => ({}));
  const answerDrafts = computed<Record<string, AnswerDraft>>(() => draftState.value[id.value] ?? {});
  const setDrafts = (d: Record<string, AnswerDraft>) => { draftState.value = { ...draftState.value, [id.value]: d }; };
  // Un choix remplace le précédent de la même question ; un choix vide (ni option ni texte) retire le brouillon.
  function setAnswerDraft(qid: string, d: AnswerDraft) {
    const { [qid]: _gone, ...rest } = answerDrafts.value;
    setDrafts(d.optionId || d.text?.trim() ? { ...rest, [qid]: d } : rest);
  }
  const clearAnswerDrafts = () => setDrafts({});

  function answerHere(qid: string, input: AnswerInput) {
    const r = applyAnswer(questions.value, qid, input);
    if (!r) return;
    setQuestions(r.questions);
    const t = trail.say("text", `Réponse à « ${r.question.text} » : ${r.said}`, "qa");
    const stillOpen = openQuestions.value.length;
    if (t && !stillOpen && t.state === "waiting-you") t.state = "active";
    const c = card.value;
    if (c && c.blocker && !stillOpen) { delete c.blocker; c.unread = 0; }
  }

  const demoGestures: Gestures = {
    answer: (qid, input) => { answerHere(qid, input); return DONE; },
    sendAnswers: (rows) => { for (const r of rows) answerHere(r.question, { optionId: r.optionId, text: r.text }); return DONE; },
    askClarification: (qid, text) => {
      const next = applyClarification(questions.value, qid, text);
      if (!next) return DONE;
      setQuestions(next);
      // L'agent répond avec le prochain `followup`, un instant plus tard.
      setTimeout(() => { const replied = applyAgentReply(questions.value, qid); if (replied) setQuestions(replied); }, 900);
      return DONE;
    },
  };
  const coreGestures: Gestures = {
    answer: (qid, input) => a.act(`answer:${qid}`, { kind: "answer", task: id.value, question: qid, ...(input.optionId ? { optionId: input.optionId } : {}), ...(input.text?.trim() ? { text: input.text.trim() } : {}) }),
    // Un seul lot : une commande `answers` pour toutes les réponses (le cœur n'est relancé qu'une fois).
    sendAnswers: (rows) => a.act("answers", { kind: "answers", task: id.value, answers: rows }),
    askClarification: (qid, text) => a.act(`clarify:${qid}`, { kind: "clarify", task: id.value, question: qid, text }),
  };
  const g = () => (demo.value ? demoGestures : coreGestures);

  // Ce que l'interface peut offrir : tout en démo ; sur un cœur, seulement ce que `capabilities` annonce (`clarify` demande l'effet).
  const can = computed(() => ({ answer: demo.value || gw.can("answer"), answers: !demo.value && gw.can("answers"), clarify: demo.value || gw.can("clarify") }));
  const patch = (d: CardDetail): CardDetail => (overrides.value[id.value] ? { ...d, questions: overrides.value[id.value]! } : d);

  return {
    questions, openQuestions, can, patch, answerDrafts, setAnswerDraft, clearAnswerDrafts,
    answer: (qid: string, input: AnswerInput) => g().answer(qid, input),
    sendAnswers: (rows: AnswerRow[]) => g().sendAnswers(rows),
    askClarification: (qid: string, text: string) => g().askClarification(qid, text),
  };
}
