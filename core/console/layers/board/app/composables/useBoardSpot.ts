// The click on a tile's « Suit 12 » (card 640): what it needs to make the followed card stand out on the board's page (`TILE_FOLLOW`). A card the
// page draws, in a folded lane too, is shown; any other (filtered out, another board's) keeps its link to its page.
import type { PlacedCard, TileFollow } from "../../../../app/utils/tile";
import { TILE_FOLLOW } from "../../../../app/utils/tile";

type Drawn = { columns: readonly { groups: readonly { cards: readonly PlacedCard[] }[]; states: readonly { cards: readonly PlacedCard[] }[] }[]; strays: readonly PlacedCard[] };

const LIT_MS = 1800;

export function useBoardSpot(to: TileFollow["to"], drawn: () => Drawn, lanes: () => readonly { lot: string; folded: boolean }[] | undefined, unfold: (lot: string) => void): TileFollow {
  /** Each card drawn in the columns, with its lot: the strays are drawn outside the lanes. */
  const lots = computed(() => new Map(drawn().columns.flatMap((c) => [...c.groups, ...c.states].flatMap((x) => x.cards)).map((p) => [p.card.id, p.card.lot])));
  const strays = computed(() => new Set(drawn().strays.map((p) => p.card.id)));
  const laneOf = (id: number) => lanes()?.find((l) => l.lot === lots.value.get(id));
  const shown = (id: number) => strays.value.has(id) || (lots.value.has(id) && (!lanes() || !!laneOf(id)));
  const lit = ref(0);
  let out: ReturnType<typeof setTimeout> | undefined;
  const spot = async (id: number) => {
    clearTimeout(out);
    lit.value = 0;
    const lane = strays.value.has(id) ? undefined : laneOf(id);
    if (lane?.folded) unfold(lane.lot);
    await nextTick();   // the lane's tiles are drawn, and a card lit already is put out first
    await allNear();   // every tile is whole before the page scrolls: those it passes would grow on its way and push the card off the screen
    lit.value = id;
    out = setTimeout(() => { lit.value = 0; }, LIT_MS);
  };
  onScopeDispose(() => clearTimeout(out));
  const follow: TileFollow = { to, shown, spot, lit };
  provide(TILE_FOLLOW, follow);
  return follow;
}
