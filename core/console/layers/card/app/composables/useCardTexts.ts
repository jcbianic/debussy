// A file is read apart from the card (what the console polls is cheap); a deposit never changes, so it is never read again.
export function useCardTexts(card: () => string, shown: () => readonly { id: number; name: string }[]) {
  const api = useCardsApi();
  const { t } = useI18n();
  const texts = ref<Record<number, string>>({});
  async function read() {
    for (const d of shown()) {
      if (!cardArtifactIsText(d) || texts.value[d.id] !== undefined) continue;
      texts.value = { ...texts.value, [d.id]: "…" };
      const text = await api.text(card(), d.id).catch(() => t("card.texts.unreadable"));
      texts.value = { ...texts.value, [d.id]: text };
    }
  }
  onMounted(() => watch(() => [card(), ...shown().map((d) => d.id)].join(","), () => { void read(); }, { immediate: true }));
  return texts;
}
