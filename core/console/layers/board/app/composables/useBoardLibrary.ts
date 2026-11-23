// The Library's boards (ADR 0093, D5): the boards the plugged sources offer, read when the page is shown (the brick reads git: never polled) and again
// after a pull; the screen of trust of one, read and written nowhere; its pull, at the version the screen showed. A refusal stays in `failure`.
import type { BoardOffer, BoardPreview } from "../utils/boardLibrary";

export function useBoardLibrary(gateway = useGateway()) {
  const { busy, failure, run } = useAct();
  const offers = useAsyncData<BoardOffer[]>("library-boards", () => gateway<BoardOffer[]>("/api/library/boards"), { server: false, lazy: true });

  /** What pulling the board would write and grant; null when the brick refused (its why in `failure`). */
  async function preview(word: string, source: string): Promise<BoardPreview | null> {
    let shown: BoardPreview | null = null;
    await run(async () => { shown = await gateway<BoardPreview>(`/api/library/boards/${encodeURIComponent(word)}/preview`, { query: { source } }); });
    return shown;
  }
  /** Returns true when the board was pulled. */
  async function pull(word: string, source: string, version: string): Promise<boolean> {
    if (!(await run(() => gateway(`/api/library/boards/${encodeURIComponent(word)}/pull`, { method: "POST", body: { source, version } })))) return false;
    await offers.refresh();
    return true;
  }
  return { offers: offers.data, preview, pull, busy, failure };
}
