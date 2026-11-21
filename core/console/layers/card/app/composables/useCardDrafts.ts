// What the Director has begun on a card and not sent: the answers drafted to its questionnaires, the feedback queued on its captures and
// the answers begun in the boxes of its dag.
// They are kept in `sessionStorage` per card, as the diff's review queue is, so that the card's tab and an artifact's page, which both
// draw them, read the same ones and going between the two loses nothing. A browser that keeps nothing: they live as long as the page.
import { cardDraftsRead, cardKept, cardDraftsStore, type CardAnswerDrafts, type CardBoxDrafts, type CardCaptureDrafts } from "../utils/cards";

export function useCardDrafts(card: () => string) {
  const answers = ref<CardAnswerDrafts>({});
  const captures = ref<CardCaptureDrafts>({});
  const boxes = ref<CardBoxDrafts>({});   // what is begun in the boxes of a dag, by `<type>:<box>`, with the print of each question drafted
  const load = () => {
    let raw: string | null = null;
    try { raw = globalThis.sessionStorage?.getItem(cardDraftsStore(card())) ?? null; } catch { /* a browser that keeps nothing */ }
    const kept = cardDraftsRead(raw);
    answers.value = kept.answers;
    captures.value = kept.captures;
    boxes.value = kept.boxes;
  };
  const keep = () => {
    try {
      if (Object.keys(answers.value).length || Object.keys(captures.value).length || Object.keys(boxes.value).length) globalThis.sessionStorage?.setItem(cardDraftsStore(card()), cardKept({ answers: answers.value, captures: captures.value, boxes: boxes.value }));
      else globalThis.sessionStorage?.removeItem(cardDraftsStore(card()));
    } catch { /* the drafts live as long as the page */ }
  };
  watch(card, load);
  watch([answers, captures, boxes], keep, { deep: true, flush: "sync" });
  onMounted(load);
  return { answers, captures, boxes };
}
