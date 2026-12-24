// The texts of the version shown, read apart from the card, for what the console polls is cheap. Each is read line by line, as the brick numbers it and a comment names it (`sources`),
// or as it is where that cannot be (`texts`). They are what the reader opened the card for: the server draws the page with them, but for a long one.
import type { CardSource } from "../utils/cards";

export interface CardDocuments { texts: Readonly<Record<number, string>>; sources: Readonly<Record<number, CardSource>> }

/** How many characters the server draws: the page waits for the whole of a text, which would hold back its frame beyond a few hundred lines. */
const LONG = 40_000;

const NONE: CardDocuments = { texts: {}, sources: {} };

/** Those of the deposits `shown`, which the card says once `read`. `form`: a file alone has a text to show. */
export function useCardDocuments(card: () => string, shown: () => { form?: string; deposits: readonly { id: number; name: string }[] }, read: Promise<unknown>) {
  const api = useCardsApi();
  const { t } = useI18n();
  const asked = computed(() => { const { form, deposits } = shown(); return cardLineCommentable(form ?? "") ? deposits.filter(cardArtifactIsText).map((d) => d.id) : []; });
  /** What the page has read, deposit by deposit. One never changes: read line by line, it is not read again, nor let go with its key's answer, which an act of the tab makes old. */
  const documents = shallowRef(NONE);
  const all = async (id: string): Promise<CardDocuments> => {
    const had = documents.value;
    const got = await Promise.all(asked.value.map(async (n) => {
      const source = had.sources[n] ?? await api.source(id, n).catch(() => null);
      return { n, source, text: source ? "" : await api.text(id, n).catch(() => t("card.texts.unreadable")) };
    }));
    return { texts: Object.fromEntries(got.filter((d) => !d.source).map((d) => [d.n, d.text])), sources: Object.fromEntries(got.flatMap((d) => (d.source ? [[d.n, d.source]] : []))) };
  };
  const reading = useRead<CardDocuments | undefined>(
    () => `card-documents-${card()}:${asked.value.join(",")}`,
    async () => { const got = await soon(all(card())); return import.meta.server && JSON.stringify(got ?? "").length > LONG ? undefined : got; },
    { after: read },
  );
  watch(() => reading.data.value, (got) => {
    if (got) documents.value = { texts: { ...documents.value.texts, ...got.texts }, sources: { ...documents.value.sources, ...got.sources } };
  }, { immediate: true, flush: "sync" });
  useReadingFont(() => !!reading.data.value && shown().deposits.some(cardArtifactIsMarkdown));
  return { documents, ready: readSoon(readReady(reading), read) };
}
