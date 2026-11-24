// A card has arrived, from another card: what the reader of the screen is told (« Carte #n : titre », the page's and the panel's live region) and the
// number marked a moment, which is the signal under reduced motion, where nothing slides. `arrive` is called once the slide is over; a second one starts the delay again.
const MARK_MS = 1500;

export function useCardArrival() {
  const { t } = useI18n();
  const live = ref("");
  const marked = ref(false);
  let timer: ReturnType<typeof setTimeout> | undefined;
  onBeforeUnmount(() => clearTimeout(timer));
  const arrive = (card: { id: number; title: string }) => {
    live.value = t("card.arrived", { n: card.id, title: card.title });
    marked.value = true;
    clearTimeout(timer);
    timer = setTimeout(() => { marked.value = false; }, MARK_MS);
  };
  return { live, marked, arrive };
}
