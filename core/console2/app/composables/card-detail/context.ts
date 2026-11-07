// Ce que partagent les modules de la fiche d'une carte : la carte, le mode (démo ou cœur), la passerelle, le détail de base lu au cœur ou simulé.
// Chaque module (questions, pistes, review, runs, screens, proofs, conversation, postmortem) le reçoit et choisit son adaptateur une fois : `demo` ou `core`.
import type { ComputedRef, Ref } from "vue";
import type { Card, CardDetail, Thread } from "~/data/types";
import type { CardMode } from "~/utils/cardMode";
import { useCardLoad, type CoreEntry } from "./load";

export type CardCtx = {
  id: ComputedRef<string>;
  card: ComputedRef<Card | undefined>;
  demo: ComputedRef<boolean>;
  mode: ComputedRef<CardMode>;
  gw: ReturnType<typeof useGateway>;
  core: Ref<Record<string, CoreEntry>>;
  reloadNow: () => Promise<unknown>;
  baseDetail: ComputedRef<CardDetail>;
  threadFor: (ref: string) => Thread | undefined;
  load: ReturnType<typeof useCardLoad>;   // état de la lecture (status, refreshing, reload, closed…)
};

export function useCardCtx(task: Ref<string> | string): CardCtx & { cards: ReturnType<typeof useConsole>["cards"] } {
  const { cards, card: cardOf, threadFor, steps, gw } = useConsole();
  const id = computed(() => toValue(task));
  const card = computed(() => cardOf(id.value));
  const load = useCardLoad(id, card, steps, gw);
  return { id, card, demo: load.demo, mode: load.mode, gw, core: load.core, reloadNow: load.reloadNow, baseDetail: load.baseDetail, threadFor, load, cards };
}
