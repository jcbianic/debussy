// Les tranches de la fiche d'une carte : chaque onglet lit une petite interface (4 à 10 membres) au lieu des ~50 de `useCardDetail`.
// Une tranche ne contient aucune règle : elle nomme ce dont un onglet a besoin et laisse le reste à l'assemblage (useCardDetail : lecture au cœur,
// surcouches de la démo, écritures). Un onglet qui veut un geste de plus l'ajoute ici, pas dans son composant.
import type { Ref } from "vue";

type Task = Ref<string> | string;

// Les réponses aux questions (onglet Questions).
export function useCardQuestions(task: Task) {
  const cd = useCardDetail(task);
  return {
    detail: cd.detail, mode: cd.mode, closed: cd.closed, isSending: cd.isSending,
    can: computed(() => ({ answers: cd.can.value.answers, clarify: cd.can.value.clarify })),
    answer: cd.answer, sendAnswers: cd.sendAnswers, answerDrafts: cd.answerDrafts, setAnswerDraft: cd.setAnswerDraft, clearAnswerDrafts: cd.clearAnswerDrafts, askClarification: cd.askClarification,
  };
}

// Le dialogue avec la session d'une carte : répondre (Conception, Échanges), écrire à l'orchestrateur, demander où l'on en est (en-tête, fil).
export function useCardConversation(task: Task) {
  const cd = useCardDetail(task);
  return {
    mode: cd.mode, closed: cd.closed, isSending: cd.isSending,
    can: computed(() => ({ answer: cd.can.value.answer, message: cd.can.value.message, ask: cd.can.value.ask })),
    answer: cd.answer, sendMessage: cd.sendMessage, askStatus: cd.askStatus,
  };
}

// Les pistes : en choisir une, et commenter les maquettes (démo).
export function useCardPistes(task: Task) {
  const cd = useCardDetail(task);
  return {
    mode: cd.mode, isSending: cd.isSending, can: computed(() => ({ piste: cd.can.value.piste })), choosePiste: cd.choosePiste,
    artComments: cd.artComments, addArtComment: cd.addArtComment, removeArtComment: cd.removeArtComment, sendArtComments: cd.sendArtComments, artDraftCount: cd.artDraftCount,
  };
}

// Les écrans simulés : commentaires d'artefacts, captures régénérées, revues (démo seulement ; sur un cœur, ProofImages).
export function useCardScreens(task: Task) {
  const cd = useCardDetail(task);
  return {
    mode: cd.mode,
    artComments: cd.artComments, addArtComment: cd.addArtComment, removeArtComment: cd.removeArtComment, sendArtComments: cd.sendArtComments, artDraftCount: cd.artDraftCount,
    regenShots: cd.regenShots, shotReview: cd.shotReview, setShotReview: cd.setShotReview,
  };
}

// Les preuves visuelles d'un cœur : revue, commentaires ancrés, régénération.
export function useCardProofs(task: Task) {
  const cd = useCardDetail(task);
  return {
    isSending: cd.isSending,
    can: computed(() => ({ proofReview: cd.can.value.proofReview, proofComment: cd.can.value.proofComment, proofRegenerate: cd.can.value.proofRegenerate })),
    reviewProof: cd.reviewProof, regenerateProof: cd.regenerateProof, proofDrafts: cd.proofDrafts, addProofDraft: cd.addProofDraft, removeProofDraft: cd.removeProofDraft, sendProofDrafts: cd.sendProofDrafts,
  };
}

// Les retours sur le diff.
export function useCardReview(task: Task) {
  const cd = useCardDetail(task);
  return { mode: cd.mode, isSending: cd.isSending, comments: cd.comments, draftCount: cd.draftCount, addComment: cd.addComment, removeComment: cd.removeComment, sendComments: cd.sendComments };
}

// Les runs de tests : la démo les relance et les fait avancer.
export function useCardRuns(task: Task) {
  const cd = useCardDetail(task);
  return { rerun: cd.rerun, runningCount: cd.runningCount };
}

// Le post-mortem d'une carte livrée.
export function useCardPostmortem(task: Task) {
  const cd = useCardDetail(task);
  return { detail: cd.detail, mode: cd.mode, isSending: cd.isSending, can: computed(() => ({ postmortem: cd.can.value.postmortem })), recordPostmortem: cd.recordPostmortem };
}
