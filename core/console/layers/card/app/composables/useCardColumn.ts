// The board's cards are read at a slow pace (`COLUMN_MS`: they place the card in its column, no more; an act of the tab reads them at once), under `card-column-<board>` (not `board-cards-<board>`, which the board reads with its search and its agent), and their order alone is kept, the board's (`columnOrder`).
// The server draws the place with the page, unless it is long to come (`soon`); the region then draws it empty until it answers.
import { cardColumnActs } from "../utils/cardCommands";
import { cardColumnPlace, cardColumns, cardColumnShown, cardColumnSuite, type CardColumnSuite } from "../utils/cardColumn";

const COLUMN_MS = 30_000;

/** The suite frozen at the first step of a walk: what the page shows while it holds the card, what `cardMove` reads for the direction. Set by a step, never while rendering on the server. */
export const useCardColumnSuite = () => useState<CardColumnSuite | null>("card-column-suite", () => null);

export function useCardColumn(id: Ref<string>) {
  const api = useCardsApi();
  const { data: detail } = usePolledRead(() => `card-${id.value}`, () => api.detail(id.value), { watch: [id], fresh: true });
  const board = computed(() => detail.value?.card.board ?? "");
  const column = usePolledRead(() => `card-column-${board.value}`, async () => (board.value ? soon(api.board(board.value).then(cardColumns)) : null), { ms: COLUMN_MS });
  const awaiting = useCardsAwaitingOn(() => board.value);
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
