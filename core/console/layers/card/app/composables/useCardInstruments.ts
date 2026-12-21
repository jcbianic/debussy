// Read on demand, never on a tick: it reads the traces of their sessions, which the console does not poll, so it is its own composable, apart from `useCardRelations`. Read again when the runs of a party change (`signature`).
import type { CardInstrumentsRead } from "../utils/cardRelations";

export function useCardInstruments(id: () => string, wanted: () => { party: string; signature: string }[], shown: () => boolean) {
  const api = useCardsApi();
  const reads = ref<Record<string, CardInstrumentsRead>>({});
  const asked = new Map<string, string>();
  const unreadable = (party: string): CardInstrumentsRead => ({ card: Number(id()), party, party_name: "", readable: false, tools: [], skills: [], connectors: [], mcp: "unreadable", mcp_timed: true, board_runs: 0, servers_of_board: false });
  async function read(party: string, stamp: string) {
    asked.set(party, stamp);
    let got: CardInstrumentsRead;
    try { got = await api.instruments(id(), party); } catch { got = unreadable(party); }
    if (asked.get(party) === stamp) reads.value = { ...reads.value, [party]: got };
  }
  watch(id, () => { reads.value = {}; });   // before the next one: its reads must land in the new card's
  watch(() => (shown() ? wanted().map((w) => `${id()}|${w.party}|${w.signature}`) : []), (stamps) => {
    for (const stamp of stamps) {
      const party = stamp.split("|")[1]!;
      if (asked.get(party) !== stamp) void read(party, stamp);
    }
  }, { immediate: true });
  return { reads };
}
