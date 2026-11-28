// The Library's boards (ADR 0093, D5): the boards the plugged sources offer, read by the layout once on each arrival on a view of the Library (the brick reads
// git: never polled), taken here by the page, and told to the layout after a pull (`onChange`, which reads them again); the screen of trust of one, read and written nowhere; its pull with its whole tree, at the versions the screen showed, its repository
// slots named. A refusal stays in `failure`.
import { BOARD_LIBRARY_KEY, boardsTally, pullVersions, type BoardOffer, type BoardPreview } from "../utils/boardLibrary";

/** What the layout reads for the view Boards: the offers, once on each arrival (`onLibrary`); the tally the tab wears, of what answers the `term`, by the message key of its label. */
export function useBoardLibraryTally(onLibrary: () => boolean, term: () => string = () => "") {
  const gateway = useGateway();
  const offers = useLibraryRead<BoardOffer[]>(BOARD_LIBRARY_KEY, () => gateway<BoardOffer[]>("/api/library/boards"), onLibrary);
  const tallies = { [tk("board.library.kind")]: computed(() => (offers.data.value ? boardsTally(offers.data.value, term()) : null)) };
  return { tallies, refresh: () => offers.refresh() };
}

export function useBoardLibrary(onChange: () => Promise<unknown>, gateway = useGateway()) {
  const { busy, failure, run } = useAct();
  const offers = useNuxtData<BoardOffer[]>(BOARD_LIBRARY_KEY).data;

  /** What pulling the board would write and grant; null when the brick refused (its why in `failure`). */
  async function preview(word: string, source: string): Promise<BoardPreview | null> {
    let shown: BoardPreview | null = null;
    await run(async () => { shown = await gateway<BoardPreview>(`/api/library/boards/${encodeURIComponent(word)}/preview`, { query: { source } }); });
    return shown;
  }
  /** The board of the screen pulled with its dependencies, at the versions it read, each of its slots named (`named`, owner/name by the slot's id;
   *  what names no slot of the screen is not sent); returns true when it was. */
  async function pull(screen: BoardPreview, named: Readonly<Record<string, string>> = {}): Promise<boolean> {
    const repositories = Object.fromEntries((screen.slots ?? []).map((s) => [s.id, (named[s.id] ?? "").trim()]));
    const body = { source: screen.source, version: screen.version, versions: pullVersions(screen), repositories };
    if (!(await run(() => gateway(`/api/library/boards/${encodeURIComponent(screen.word)}/pull`, { method: "POST", body })))) return false;
    await onChange();
    return true;
  }
  return { offers, preview, pull, busy, failure };
}
