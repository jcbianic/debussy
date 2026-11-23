// The Library's palettes (ADR 0092, D3): the palettes the plugged sources offer and the instance pulled, read when the page is shown (the brick
// reads git: never polled) and again after a pull; the screen of trust of one, written nowhere; its pull, at the version the screen showed. A
// refusal stays in `failure`.
import type { PaletteOffer } from "../utils/palettes";

export function useInstancePalettes(gateway = useGateway()) {
  const { busy, failure, run } = useAct();
  const offers = useAsyncData<PaletteOffer[]>("library-palettes", () => gateway<PaletteOffer[]>("/api/palettes"), { server: false, lazy: true });

  /** What pulling the palette would write; null when the brick refused (its why in `failure`). */
  async function preview(word: string, source: string): Promise<PaletteOffer | null> {
    let shown: PaletteOffer | null = null;
    await run(async () => { shown = await gateway<PaletteOffer>(`/api/palettes/${encodeURIComponent(word)}/preview`, { query: { source } }); });
    return shown;
  }
  /** Returns true when the palette was pulled. */
  async function pull(word: string, source: string, version: string): Promise<boolean> {
    if (!(await run(() => gateway(`/api/palettes/${encodeURIComponent(word)}/pull`, { method: "POST", body: { source, version } })))) return false;
    await offers.refresh();
    return true;
  }
  return { offers: offers.data, preview, pull, busy, failure };
}
