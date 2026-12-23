// The board's cards are read whole, at a slow pace (`COLUMN_MS`: they place the card in its column, no more; an act of the tab reads them at once), under `card-column-<board>` (not `board-cards-<board>`, which the board reads with its search and its agent). The order is the board's (`columnOrder`).
// The column and what awaits are read in the browser and awaited by nobody (card 596, ADR 0104 D3): the region draws its place empty until they answer.
import { cardColumnActs } from "../utils/cardCommands";
import { cardColumnPlace, cardColumnShown, cardColumnSuite, type CardColumnSuite } from "../utils/cardColumn";

const COLUMN_MS = 30_000;

/** The suite frozen at the first step of a walk: what the page shows while it holds the card, what `cardMove` reads for the direction. Set by a step, never while rendering on the server. */
export const useCardColumnSuite = () => useState<CardColumnSuite | null>("card-column-suite", () => null);

export function useCardColumn(id: Ref<string>) {
  const api = useCardsApi();
  const { data: detail } = usePolledRead(() => `card-${id.value}`, () => api.detail(id.value), { watch: [id], fresh: true });
  const board = computed(() => detail.value?.card.board ?? "");
  const { column, awaiting } = browserReads(() => ({
    column: usePolledRead(() => `card-column-${board.value}`, async () => (board.value ? api.board(board.value) : null), { ms: COLUMN_MS }),
    awaiting: useCardsAwaitingOn(() => board.value),
  }));
  const owed = computed(() => awaiting.cards.value.map((a) => a.card.id));
  const number = computed(() => Number(id.value));
  const known = computed(() => !!awaiting.data.value || !!awaiting.error.value);   // what awaits comes first in the column: no rank before it is known
  const live = computed(() => (column.data.value && known.value ? cardColumnSuite(column.data.value, owed.value, number.value) : null));
  const frozen = useCardColumnSuite();
  const suite = computed(() => cardColumnShown(frozen.value, live.value, number.value));
  const place = computed(() => (suite.value ? cardColumnPlace(suite.value, number.value) : null));
  const open = (by: 1 | -1) => {
    const to = by > 0 ? place.value?.next : place.value?.prev;
    if (!to || !suite.value) return;
    frozen.value = suite.value;   // the first step fixes the order: a card that changes state keeps its place
    void navigateTo(cardPath({ id: to.id }));
  };
  useCommands(() => cardColumnActs({ previous: place.value?.prev ? () => open(-1) : undefined, next: place.value?.next ? () => open(1) : undefined }));
  /** The column is still being read: the region keeps its room, empty. */
  const reading = computed(() => !!board.value && !column.error.value && (!column.data.value || !known.value));
  const rows = () => (suite.value?.rows ?? []).map((r) => r.id);
  return { place, reading, open, rows };
}
