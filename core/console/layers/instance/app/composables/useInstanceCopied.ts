import { copiedKey } from "../utils/palettes";

export function useInstanceCopied<O>(folder: "palettes" | "styles", onChange: () => Promise<unknown>, gateway = useGateway()) {
  const { busy, failure, run } = useAct();
  const offers = useNuxtData<O[]>(copiedKey(folder)).data;

  async function preview(word: string, source: string): Promise<O | null> {
    let shown: O | null = null;
    await run(async () => { shown = await gateway<O>(`/api/${folder}/${encodeURIComponent(word)}/preview`, { query: { source } }); });
    return shown;
  }
  async function pull(word: string, source: string, version: string): Promise<boolean> {
    if (!(await run(() => gateway(`/api/${folder}/${encodeURIComponent(word)}/pull`, { method: "POST", body: { source, version } })))) return false;
    await onChange();
    return true;
  }
  return { offers, preview, pull, busy, failure };
}
