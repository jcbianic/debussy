// A board's page cut into lanes, one a lot (card 597): the mode, kept per board in the cookie `board-by-lot-<board>` (off by default), and each lane's fold, for as
// long as the page is open: the Director's gesture, else folded when its lot is not open, unless a filter narrows the page (then nothing is hidden by default). `lots` is undefined
// when the board does not offer them (a post's board): there is no mode then, and `byLot` says so. The rule of which lanes exist and what they count is `boardLanes`'s.
import type { Lane } from "../../../../app/utils/columnOrder";
import { boardLanes } from "../utils/boardLanes";
import type { CardColumn } from "../../../../app/utils/tile";
import type { CardSplit } from "../../../../app/utils/split";

type Lot = { name: string; state: Lane["state"] };

export function useBoardLanes(board: string, drawn: () => { columns: CardColumn[]; splits: CardSplit[] }, lots: () => readonly Lot[] | undefined, owed: () => readonly number[], narrowed: () => boolean) {
  const on = usePref<boolean>(`board-by-lot-${board}`, false);
  const folds = ref<Record<string, boolean>>({});
  /** The mode, or undefined when the board does not offer it (no switch to draw). */
  const byLot = computed(() => (lots() ? on.value : undefined));
  const toggle = () => { on.value = !on.value; };
  const lanes = computed<Lane[] | undefined>(() => {
    const offered = lots();
    if (!offered || !on.value) return undefined;
    return boardLanes(drawn(), offered, owed()).map((l) => ({ ...l, folded: folds.value[l.lot] ?? (l.state !== "open" && !narrowed()) }));
  });
  /** A lane folded or unfolded by the Director, against what its lot says. */
  const foldLane = (lot: string) => {
    const now = lanes.value?.find((l) => l.lot === lot)?.folded ?? false;
    folds.value = { ...folds.value, [lot]: !now };
  };
  return { byLot, toggle, lanes, foldLane };
}
