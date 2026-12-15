// A card's place in its column, for its region (ADR 0104 D3; card 497): the board's cards read once, whole, under `card-column-<board>` (not `board-cards-<board>`, which
// the board reads with its search and its agent), the cards owed to the Director from `cards-awaiting`, and the card's board from the page's own `card-<n>`.
// The order is the board's (`columnOrder`). `open` goes to the neighbour, on its default tab, as a click on the board does.
import { cardColumnActs } from "../utils/cardCommands";
import { cardColumnPlace, cardColumnShown, cardColumnSuite, type CardColumnSuite } from "../utils/cardColumn";

/** The suite frozen at the first step of a walk (card 497): what the page shows while it holds the card, what `cardMove` reads for the direction. Set by a step, never while rendering on the server. */
export const useCardColumnSuite = () => useState<CardColumnSuite | null>("card-column-suite", () => null);

export function useCardColumn(id: Ref<string>) {
  const api = useCardsApi();
  // The page awaits its own read before it draws the region, so the board is known by now; a card with no board reads nothing.
  const { data: detail, ready: detailed } = usePolledRead(() => `card-${id.value}`, () => api.detail(id.value), { watch: [id], fresh: true });
  const board = computed(() => detail.value?.card.board ?? "");
  const column = usePolledRead(() => `card-column-${board.value}`, async () => (board.value ? api.board(board.value) : null));
  const awaiting = useCardsAwaiting();
  const owed = computed(() => awaiting.cards.value.map((a) => a.card.id));
  const number = computed(() => Number(id.value));
  const live = computed(() => (column.data.value ? cardColumnSuite(column.data.value, owed.value, number.value) : null));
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
  const ready = Promise.all([detailed, column.ready, awaiting.ready]).then(() => undefined);
  /** The numbers of the suite shown: the frozen one during a walk, else the live one. */
  const rows = () => (suite.value?.rows ?? []).map((r) => r.id);
  return { place, open, rows, ready };
}
