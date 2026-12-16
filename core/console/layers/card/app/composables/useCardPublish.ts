// The publication of the Director's review on a pull request from the Diff tab or the walkthrough (card 545): an act of the Director, `publish(artifact)`, which answers when the recipe's command ended.
// What the console shows is the diff read again after it (the view's count, the last publication, a publication unsettled), never the act's answer alone. A refusal of the domain (404, 409, 422)
// is told in a toast with its why; a command that did not publish (`failed`, `timeout`) in one with its code and the end of its output. A network error shows nothing of its own.
import type { CardDiff, CardPublishRun } from "../utils/cards";
import { cardDiffKey } from "./useCardDiffRead";

const REFUSED = new Set([404, 409, 422]);

/** The pull requests of the card's diff that may be published on, taken from what the page's region read under `card-diff-<n>`, `-<artifact>` on a pull request chosen (nothing is read here: it costs no request more); the diff is asked again after an act. */
export function useCardPublish(card: () => string, pull: () => number = () => 0) {
  const key = cardDiffKey(card(), pull());   // the read on screen: the pull request chosen, else the default one
  const read = useNuxtData<{ diff: CardDiff }>(key).data;
  const sources = computed(() => (read.value?.diff.sources ?? []).filter((s) => s.publish));
  const reread = () => refreshNuxtData([key]);
  const api = useCardsApi();
  const toast = useToast();
  const { t } = useI18n();
  const { busy: publishing, failure, run } = useAct();
  const publish = async (artifact: number) => {
    let ran: CardPublishRun | undefined;
    const done = await run(async () => {
      try { ran = await api.publish(card(), artifact); } catch (e) {
        const status = (e as { statusCode?: number; status?: number } | null)?.statusCode ?? (e as { status?: number } | null)?.status;
        if (status !== undefined && REFUSED.has(status)) throw e;
      }
    });
    const got = ran as CardPublishRun | undefined;   // assigned in the act: TypeScript does not follow it
    if (!done && failure.value) toast.add({ title: failure.value, color: "error" });
    else if (got && got.outcome !== "published") toast.add({ title: got.outcome === "timeout" ? t("card.publish.timeout") : t("card.publish.failed", { code: got.code ?? "—" }), description: got.tail, color: "error" });
    await reread();
  };
  return { sources, publishing, publish };
}
