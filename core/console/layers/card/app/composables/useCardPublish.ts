// The publication of the Director's review on a pull request from the Diff tab or the walkthrough (card 545): an act of the Director, `publish(artifact)`, which answers when the recipe's command ended.
// What the console shows is the diff read again after it (the view's count, the last publication, a publication unsettled), never the act's answer alone. A refusal of the domain (404, 409, 422)
// is told in a toast with its why; a command that did not publish (`failed`, `timeout`) in one with its code and the end of its output. A network error shows nothing of its own.
import type { CardPublishRun } from "../utils/cards";

const REFUSED = new Set([404, 409, 422]);

/** `reread`: reads the card's diff again. */
export function useCardPublish(card: () => string, reread: () => Promise<unknown>) {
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
  return { publishing, publish };
}
