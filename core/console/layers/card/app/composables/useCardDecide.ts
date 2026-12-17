// A verdict taken on a card: sent to its board's decision with `seen`, the place of the last line of its journal the Director read (ADR 0102), then `refresh` (what the caller reads again).
// Shared by the card's page (useCard). `decide` is true when the verdict went through; otherwise the core's why is in `deciding.failure`, or, for the refusal STALE (a line that
// changed the gate passed since the reading), the line is in `stale`: the card is read again, `seen` moves on to it, nothing is sent by itself, and the Director decides again.
// `seen` moves on only when the page says so (`catchUp`: the band opens, an act of the page succeeded), never on a read that the changes of the ledger bring.
import type { CardChoice, CardDetail, CardRefusal } from "../utils/cards";

/** What the Director has read of each card and the refusal he met, by card number: one place for every decider of a card (the region of the verdict, the page's acts), so none is refused for what another read.
 *  Written in the browser only, never when the server renders (ADR 0104 D3; the page's first catch-up is guarded): `stale` holds files. */
export const useCardRead = () => useState<Record<string, { seen: number; stale: CardRefusal | null }>>("card-verdict-read", () => ({}));

export function useCardDecide(id: () => string, data: () => CardDetail | null | undefined, refresh: () => Promise<unknown>) {
  const api = useCardsApi();
  const deciding = useAct();
  const table = useCardRead();
  const own = () => table.value[id()] ?? { seen: 0, stale: null };
  const put = (more: Partial<{ seen: number; stale: CardRefusal | null }>) => { table.value = { ...table.value, [id()]: { ...own(), ...more } }; };
  const seen = computed({ get: () => own().seen, set: (seen) => put({ seen }) });
  const stale = computed({ get: () => own().stale, set: (stale) => put({ stale }) });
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
  /** Leaving a card lets go of what was held of it: a refusal, and the place read, which the card read again on its return renews. */
  watch(id, (_, left) => { if (left in table.value) table.value = { ...table.value, [left]: { seen: 0, stale: null } }; });
  onBeforeUnmount(() => { if (stale.value) stale.value = null; });   // an avis left behind on a page that is no card's would come back, and draw the region for nothing
  return { deciding, decide, stale, catchUp, dismiss: () => { stale.value = null; } };
}
