// Les tranches de la fiche d'une carte : chaque onglet compose les modules dont il a besoin (questions, pistes, review, runs, screens, proofs, conversation,
// postmortem) sur un contexte commun, et ne reçoit que leurs gestes. Chaque module choisit une fois son adaptateur (démo ou cœur) : aucune tranche ne le sait.
// Un onglet qui veut un geste de plus l'ajoute ici, pas dans son composant.
import type { Ref } from "vue";
import { useCardAct } from "./act";
import { useCardCtx } from "./context";
import { useConversation } from "./conversation";
import { useAnnotations, usePistes } from "./pistes";
import { usePostmortem } from "./postmortem";
import { useProofs } from "./proofs";
import { useQuestions } from "./questions";
import { useReview } from "./review";
import { useRuns } from "./runs";
import { useScreens } from "./screens";
import { useCardTrail } from "./trail";

type Task = Ref<string> | string;

// Le terrain commun d'une tranche : contexte, envoi de commandes, trace laissée par la démo.
function base(task: Task) {
  const ctx = useCardCtx(task);
  return { ctx, act: useCardAct(ctx), trail: useCardTrail(ctx) };
}

// Les réponses aux questions (onglet Questions).
export function useCardQuestions(task: Task) {
  const { ctx, act, trail } = base(task);
  const q = useQuestions(ctx, act, trail);
  return {
    mode: ctx.mode, closed: ctx.load.closed, isSending: act.isSending,
    questions: q.questions, can: computed(() => ({ answers: q.can.value.answers, clarify: q.can.value.clarify })),
    answer: q.answer, sendAnswers: q.sendAnswers, answerDrafts: q.answerDrafts, setAnswerDraft: q.setAnswerDraft, clearAnswerDrafts: q.clearAnswerDrafts, askClarification: q.askClarification,
  };
}

// Le dialogue avec la session d'une carte : répondre (Conception, Échanges), écrire à l'orchestrateur, demander où l'on en est (en-tête, fil).
export function useCardConversation(task: Task) {
  const { ctx, act, trail } = base(task);
  const q = useQuestions(ctx, act, trail);
  const c = useConversation(ctx, act);
  return {
    mode: ctx.mode, closed: ctx.load.closed, isSending: act.isSending,
    can: computed(() => ({ answer: q.can.value.answer, message: c.can.value.message, ask: c.can.value.ask })),
    answer: q.answer, sendMessage: c.sendMessage, askStatus: c.askStatus,
  };
}

// Les pistes : en choisir une, et commenter les maquettes (démo).
export function useCardPistes(task: Task) {
  const { ctx, act, trail } = base(task);
  const p = usePistes(ctx, act, trail);
  const n = useAnnotations(ctx, trail);
  return {
    mode: ctx.mode, isSending: act.isSending, can: computed(() => ({ piste: p.can.value.piste })), choosePiste: p.choosePiste,
    artComments: n.artComments, addArtComment: n.addArtComment, removeArtComment: n.removeArtComment, sendArtComments: n.sendArtComments, artDraftCount: n.artDraftCount,
  };
}

// Les écrans simulés : commentaires d'artefacts, captures régénérées, revues (démo seulement ; sur un cœur, ProofImages).
export function useCardScreens(task: Task) {
  const { ctx, trail } = base(task);
  const s = useScreens(ctx);
  const n = useAnnotations(ctx, trail);
  return {
    mode: ctx.mode,
    artComments: n.artComments, addArtComment: n.addArtComment, removeArtComment: n.removeArtComment, sendArtComments: n.sendArtComments, artDraftCount: n.artDraftCount,
    regenShots: s.regenShots, shotReview: s.shotReview, setShotReview: s.setShotReview,
  };
}

// Les preuves visuelles d'un cœur : revue, commentaires ancrés, régénération.
export function useCardProofs(task: Task) {
  const { ctx, act } = base(task);
  const p = useProofs(ctx, act);
  return {
    isSending: act.isSending, can: p.can,
    reviewProof: p.reviewProof, regenerateProof: p.regenerateProof, proofDrafts: p.proofDrafts, addProofDraft: p.addProofDraft, removeProofDraft: p.removeProofDraft, sendProofDrafts: p.sendProofDrafts,
  };
}

// Les retours sur le diff.
export function useCardReview(task: Task) {
  const { ctx, act, trail } = base(task);
  const r = useReview(ctx, act, trail);
  return { mode: ctx.mode, isSending: act.isSending, comments: r.comments, draftCount: r.draftCount, addComment: r.addComment, removeComment: r.removeComment, sendComments: r.sendComments };
}

// Les runs de tests : la démo les relance et les fait avancer.
export function useCardRuns(task: Task) {
  const { ctx } = base(task);
  const r = useRuns(ctx);
  return { rerun: r.rerun, runningCount: r.runningCount };
}

// Le post-mortem d'une carte livrée : le détail lu au cœur (jamais simulé), et le geste.
export function useCardPostmortem(task: Task) {
  const { ctx, act } = base(task);
  const p = usePostmortem(ctx, act);
  return { detail: ctx.baseDetail, mode: ctx.mode, isSending: act.isSending, can: p.can, recordPostmortem: p.recordPostmortem };
}
