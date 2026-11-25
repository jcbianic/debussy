// The Library's boards (ADR 0093, D5): the boards the plugged sources offer, read when the page is shown (the brick reads git: never polled) and again
// after a pull; the screen of trust of one, read and written nowhere; its pull with its whole tree, at the versions the screen showed, its repository
// slots named. A refusal stays in `failure`.
import { pullVersions, type BoardOffer, type BoardPreview } from "../utils/boardLibrary";

export function useBoardLibrary(gateway = useGateway()) {
  const { busy, failure, run } = useAct();
  const offers = useAsyncData<BoardOffer[]>("library-boards", () => gateway<BoardOffer[]>("/api/library/boards"), { server: false, lazy: true });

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
    await offers.refresh();
    return true;
  }
  return { offers: offers.data, preview, pull, busy, failure };
}
