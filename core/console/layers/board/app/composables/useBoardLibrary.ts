import { BOARD_LIBRARY_KEY, boardsTally, pullVersions, type BoardOffer, type BoardPreview } from "../utils/boardLibrary";

export function useBoardLibraryTally(onLibrary: () => boolean, term: () => string = () => "") {
  const gateway = useGateway();
  const offers = useLibraryRead<BoardOffer[]>(BOARD_LIBRARY_KEY, () => gateway<BoardOffer[]>("/api/library/boards"), onLibrary);
  const tallies = { [tk("board.library.kind")]: computed(() => (offers.data.value ? boardsTally(offers.data.value, term()) : null)) };
  return { tallies, refresh: () => offers.refresh() };
}

export function useBoardLibrary(onChange: () => Promise<unknown>, gateway = useGateway()) {
  const { busy, failure, run } = useAct();
  const offers = useNuxtData<BoardOffer[]>(BOARD_LIBRARY_KEY).data;

  async function preview(word: string, source: string): Promise<BoardPreview | null> {
    let shown: BoardPreview | null = null;
    await run(async () => { shown = await gateway<BoardPreview>(`/api/library/boards/${encodeURIComponent(word)}/preview`, { query: { source } }); });
    return shown;
  }
  async function pull(screen: BoardPreview, named: Readonly<Record<string, string>> = {}): Promise<boolean> {
    const repositories = Object.fromEntries((screen.slots ?? []).map((s) => [s.id, (named[s.id] ?? "").trim()]));
    const body = { source: screen.source, version: screen.version, versions: pullVersions(screen), repositories };
    if (!(await run(() => gateway(`/api/library/boards/${encodeURIComponent(screen.word)}/pull`, { method: "POST", body })))) return false;
    await onChange();
    return true;
  }
  return { offers, preview, pull, busy, failure };
}
