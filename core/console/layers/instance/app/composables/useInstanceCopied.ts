// A kind of the Library copied as data (ADR 0093: the palettes, D3, and the styles, D12), as the brick serves it (`/palettes`, `/styles`):
// what the plugged sources offer and the instance pulled, read when the page is shown (the brick reads git: never polled) and again after a
// pull; the screen of trust of one, written nowhere; its pull, at the version the screen showed. A refusal stays in `failure`.
export function useInstanceCopied<O>(folder: "palettes" | "styles", gateway = useGateway()) {
  const { busy, failure, run } = useAct();
  const offers = useAsyncData<O[]>(`library-${folder}`, () => gateway<O[]>(`/api/${folder}`), { server: false, lazy: true });

  /** What pulling it would write; null when the brick refused (its why in `failure`). */
  async function preview(word: string, source: string): Promise<O | null> {
    let shown: O | null = null;
    await run(async () => { shown = await gateway<O>(`/api/${folder}/${encodeURIComponent(word)}/preview`, { query: { source } }); });
    return shown;
  }
  /** Returns true when it was pulled. */
  async function pull(word: string, source: string, version: string): Promise<boolean> {
    if (!(await run(() => gateway(`/api/${folder}/${encodeURIComponent(word)}/pull`, { method: "POST", body: { source, version } })))) return false;
    await offers.refresh();
    return true;
  }
  return { offers: offers.data, preview, pull, busy, failure };
}
