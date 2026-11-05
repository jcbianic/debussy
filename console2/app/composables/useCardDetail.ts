import { contexts } from "~/data/mock";
import type { Card, Tokens } from "~/data/types";
import { useCardActions } from "./card-detail/actions";
import { useCardLoad } from "./card-detail/load";
import { useCardOverlays } from "./card-detail/overlays";
import { boardOf, nextDecision } from "~/utils/nextDecision";

export type { ActionResult, ProofDraft } from "./card-detail/actions";
// Au-delà, une précision sans tour d'agent est dite en panne (l'effet du cœur est asynchrone et peut ne rien produire).
export const CLARIFY_TIMEOUT_MIN = 1.5;

// Détail d'une carte + état mutable (réponses aux questions) + navigation entre cartes proches : l'assemblage de trois morceaux
// (card-detail/load : lecture au cœur ; overlays : surcouches locales ; actions : écritures) et ce qui ne leur appartient pas (totaux, voisines).
// `index` est 1-based (position dans la liste complète, carte courante incluse) ; le total est `list.length + 1`.
export function useCardDetail(task: Ref<string> | string) {
  const { cards, card: cardOf, threadFor, steps, gw } = useConsole();
  const id = computed(() => toValue(task));
  const card = computed(() => cardOf(id.value));
  const { full, core, entry, status, refreshing, reload, reloadNow, closed, baseDetail } = useCardLoad(id, card, steps, gw);
  const o = useCardOverlays(id, card, full, baseDetail, threadFor);
  const { detail } = o;
  const a = useCardActions(id, gw, full, core, reloadNow, o);

  const totals = computed(() => {
    const done = detail.value.steps.filter((s) => s.status !== "planned");
    const tokens = done.reduce<Tokens>((a, s) => ({ in: a.in + s.tokens.in, out: a.out + s.tokens.out, cache: a.cache + s.tokens.cache }), { in: 0, out: 0, cache: 0 });
    return {
      min: done.reduce((a, s) => a + s.min, 0), humanWaitMin: done.reduce((a, s) => a + s.humanWaitMin, 0), tokens,
      cost: Math.round(done.reduce((a, s) => a + s.cost, 0) * 100) / 100,
    };
  });

  const siblings = computed<{ label: string; index: number; list: Card[]; prev?: Card; next?: Card }>(() => {
    const c = card.value;
    if (!c) return { label: "", index: 0, list: [] };
    const sameTheme = c.theme ? cards.value.filter((x) => x.theme === c.theme) : [];
    const byTheme = sameTheme.length >= 2;
    const group = byTheme ? sameTheme : cards.value.filter((x) => x.context === c.context);
    const label = byTheme ? c.theme! : (contexts.find((x) => x.id === c.context)?.label ?? c.context);
    const full = [...group].sort((a, b) => a.sinceMin - b.sinceMin);
    const i = full.findIndex((x) => x.task === c.task);
    const n = full.length;
    return {
      label, index: i + 1, list: full.filter((x) => x.task !== c.task),
      ...(n >= 2 ? { prev: full[(i - 1 + n) % n]!, next: full[(i + 1) % n]! } : {}),
    };
  });

  return {
    detail, full, closed, status, refreshing, reload, loadError: computed(() => entry.value?.error), siblings, totals,
    can: a.can, recordPostmortem: a.recordPostmortem, isSending: a.isSending, answer: a.answer,
    sendAnswers: a.sendAnswers, answerDrafts: a.answerDrafts, setAnswerDraft: a.setAnswerDraft, clearAnswerDrafts: a.clearAnswerDrafts,
    askClarification: a.askClarification, askStatus: a.askStatus, sendMessage: a.sendMessage,
    sendComments: a.sendComments, choosePiste: a.choosePiste, reviewProof: a.reviewProof, commentProof: a.commentProof, regenerateProof: a.regenerateProof,
    proofDrafts: a.proofDrafts, addProofDraft: a.addProofDraft, removeProofDraft: a.removeProofDraft, sendProofDrafts: a.sendProofDrafts,
    openQuestions: o.openQuestions, comments: o.comments, draftCount: o.draftCount, addComment: o.addComment, removeComment: o.removeComment,
    rerun: o.rerun, runningCount: o.runningCount, artComments: o.artComments, artDraftCount: o.artDraftCount, addArtComment: o.addArtComment, removeArtComment: o.removeArtComment, sendArtComments: o.sendArtComments,
    regenShots: o.regenShots, shotReview: o.shotReview, setShotReview: o.setShotReview,
  };
}

// Après un Go ou un Valider sur la fiche (proposition 2026-11-04-d8) : la colonne de la carte sur son tableau, relevée avant l'envoi
// (le verdict la déplace aussitôt), puis la suivante qui attend le même verdict, relue sur l'état courant des cartes.
export function useNextDecision() {
  const { columnsFor, card: cardOf } = useConsole();
  const columnOf = (c: Card): Card[] => [...(columnsFor(boardOf(c)).find((s) => s.id === c.step)?.cards ?? [c])];
  const after = (column: Card[], decided: Card): { next?: Card; board: string } => {
    const now = column.flatMap((x) => (x.task === decided.task ? [x] : (cardOf(x.task) ? [cardOf(x.task)!] : [])));
    return { next: nextDecision(now, decided.task, decided.step), board: `/board/${boardOf(decided)}` };
  };
  return { columnOf, after };
}
