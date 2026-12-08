// The sources of the files of text a card's tab shows with a margin, line by line as the brick numbers them, by deposit, with the revision each has (the text compared with the version before it): each read once,
// when it is shown. What the Director comments goes to the card's feedback buffer (`useCardFeedback`); the artifact's page reads its one file with `useCardSource`.
import type { CardSource } from "../utils/cards";
export function useCardSources(card: () => string, shown: () => readonly { id: number; name: string }[]) {
  const api = useCardsApi();
  const sources = ref<Record<number, CardSource>>({});
  async function read() {
    for (const d of shown()) {
      if (!cardArtifactIsText(d) || sources.value[d.id]) continue;
      const read = await api.source(card(), d.id).catch(() => null);
      if (read) sources.value = { ...sources.value, [d.id]: read };
    }
  }
  onMounted(() => watch(() => [card(), ...shown().map((d) => d.id)].join(","), () => { void read(); }, { immediate: true }));
  return sources;
}
