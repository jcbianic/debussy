// What the Director has begun on a card and not sent: the answers drafted to its questionnaires and the feedback queued on its captures.
// They are kept in `sessionStorage` per card, as the diff's review queue is, so that the card's tab and an artifact's page, which both
// draw them, read the same ones and going between the two loses nothing. A browser that keeps nothing: they live as long as the page.
import { cardDraftsRead, cardDraftsStore, type CardAnswerDrafts, type CardCaptureDrafts } from "../utils/cards";

export function useCardDrafts(card: () => string) {
  const answers = ref<CardAnswerDrafts>({});
  const captures = ref<CardCaptureDrafts>({});
  const load = () => {
    let raw: string | null = null;
    try { raw = globalThis.sessionStorage?.getItem(cardDraftsStore(card())) ?? null; } catch { /* a browser that keeps nothing */ }
    const kept = cardDraftsRead(raw);
    answers.value = kept.answers;
    captures.value = kept.captures;
  };
  const keep = () => {
    try {
      if (Object.keys(answers.value).length || Object.keys(captures.value).length) globalThis.sessionStorage?.setItem(cardDraftsStore(card()), JSON.stringify({ answers: answers.value, captures: captures.value }));
      else globalThis.sessionStorage?.removeItem(cardDraftsStore(card()));
    } catch { /* the drafts live as long as the page */ }
  };
  watch(card, load);
  watch([answers, captures], keep, { deep: true, flush: "sync" });
  onMounted(load);
  return { answers, captures };
}
