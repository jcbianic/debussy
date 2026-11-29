// A verdict taken on a card: sent to its board's decision with `seen`, the place of the last line of its journal the Director read (ADR 0102), then `refresh` (what the caller reads again).
// Shared by the card's page (useCard). `decide` is true when the verdict went through; otherwise the core's why is in `deciding.failure`, or, for the refusal STALE (a line that
// changed the gate passed since the reading), the line is in `stale`: the card is read again, `seen` moves on to it, nothing is sent by itself, and the Director decides again.
// `seen` moves on only when the page says so (`catchUp`: the band opens, an act of the page succeeded), never on a read that the changes of the ledger bring.
import type { CardChoice, CardDetail, CardRefusal } from "../utils/cards";

export function useCardDecide(id: () => string, data: () => CardDetail | null | undefined, refresh: () => Promise<unknown>) {
  const api = useCardsApi();
  const deciding = useAct();
  const seen = ref(0);
  const stale = ref<CardRefusal | null>(null);
  /** The Director has read the card as it is now. */
  const catchUp = () => { const d = data(); if (d) seen.value = d.seen; };
  const decide = async (choice: CardChoice) => {
    const from = seen.value;
    const done = await deciding.run(async () => {
      try {
        await api.decide(id(), { ...choice, seen: from });
        stale.value = null;
      } catch (e) {
        if ((e as { data?: { code?: string } } | null)?.data?.code !== "STALE") throw e;
        await refresh();
        const d = data();
        const line = d?.journal.find((l) => l.id === d.gate);
        if (!d || !line) throw e;
        stale.value = { line, from, to: d.seen, choice };
        seen.value = d.seen;
        return;
      }
      await refresh();
    });
    return done && !stale.value;
  };
  watch(id, () => { stale.value = null; seen.value = 0; });
  return { deciding, decide, stale, catchUp, dismiss: () => { stale.value = null; } };
}
