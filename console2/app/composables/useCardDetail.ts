import { contexts } from "~/data/mock";
import type { Card, Tokens } from "~/data/types";
import { useCardAct } from "./card-detail/act";
import { useCardCtx } from "./card-detail/context";
import { useConversation } from "./card-detail/conversation";
import { useAnnotations, usePistes } from "./card-detail/pistes";
import { useQuestions } from "./card-detail/questions";
import { useReview } from "./card-detail/review";
import { useRuns } from "./card-detail/runs";
import { useScreens } from "./card-detail/screens";
import { useCardTrail } from "./card-detail/trail";
import { boardOf, nextDecision } from "~/utils/nextDecision";

export type { ActionResult, ProofDraft } from "./card-detail/types";

// Détail d'une carte : ce que la page lit (le détail, son état de lecture, les voisines, les totaux, les décomptes). L'assemblage de la lecture au cœur
// (card-detail/load), de la trace de la démo (trail) et de chaque module à adaptateurs (questions, pistes, review, runs, screens). Les gestes ne sont pas
// ici : chaque onglet les prend dans sa tranche (card-detail/slices).
// `index` est 1-based (position dans la liste complète, carte courante incluse) ; le total est `list.length + 1`.
export function useCardDetail(task: Ref<string> | string) {
  const ctx = useCardCtx(task);
  const { cards, card, demo, mode, load } = ctx;
  const act = useCardAct(ctx);
  const trail = useCardTrail(ctx);
  const questions = useQuestions(ctx, act, trail);
  const pistes = usePistes(ctx, act, trail);
  const annotations = useAnnotations(ctx, trail);
  const review = useReview(ctx, act, trail);
  const runs = useRuns(ctx);
  const screens = useScreens(ctx);
  const conversation = useConversation(ctx, act);

  // La démo pose ses surcouches sur le détail de base ; un cœur le sert tel quel.
  const detail = computed(() => (demo.value ? [questions.patch, runs.patch, pistes.patch, screens.patch, trail.patch].reduce((d, p) => p(d), ctx.baseDetail.value) : ctx.baseDetail.value));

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
    detail, mode, closed: load.closed, status: load.status, refreshing: load.refreshing, reload: load.reload, loadError: computed(() => load.entry.value?.error), siblings, totals,
    openQuestions: questions.openQuestions, draftCount: review.draftCount, artDraftCount: annotations.artDraftCount, runningCount: runs.runningCount,
    can: computed(() => ({ message: conversation.can.value.message })),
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
