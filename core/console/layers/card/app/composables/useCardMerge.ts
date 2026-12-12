// The merge of a pull request from the Diff tab (card 471): an act of the Director, `merge(artifact)`, which answers when the command ended (up to two and a half minutes).
// What the console shows is never the act's answer but the diff read again after it: the server's state (`running`, `failed`, gone when merged) is the one truth, so a network
// error or a relay that gave up before the merge ended shows nothing of its own. Only a refusal of the domain (409, 422, 404) is told, in a toast.
import type { CardMergeRun } from "../utils/cards";

const REFUSED = new Set([404, 409, 422]);

/** `reread`: reads the card's diff again (what the region already does when its journal grows). */
export function useCardMerge(card: () => string, reread: () => Promise<unknown>) {
  const api = useCardsApi();
  const toast = useToast();
  const { busy: merging, failure, run } = useAct();
  const merge = async (artifact: number) => {
    const done = await run(async () => {
      try { return await api.merge(card(), artifact) as CardMergeRun; } catch (e) {
        const status = (e as { statusCode?: number; status?: number } | null)?.statusCode ?? (e as { status?: number } | null)?.status;
        if (status !== undefined && REFUSED.has(status)) throw e;
      }
    });
    if (!done && failure.value) toast.add({ title: failure.value, color: "error" });
    await reread();
  };
  return { merging, merge };
}

