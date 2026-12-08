// The view of a text a card's tab or an artifact's page shows (`?view=`: Formaté, Source or Changements), kept in the address so that a reload
// reopens it. Not `?vue=`, which is the tab of the card: the two sit in the same address. `offered` is what the version offers (`cardViews`),
// null while its source is not read: the address is believed until then, and never rewritten, since `changes` is known only from the source.
// Once it is read, a view the version does not offer reads as the first one it offers, and the address follows.
import type { CardTextView } from "../utils/cardText";

const known = (v: unknown): CardTextView | undefined => (v === "source" || v === "changes" ? v : undefined);

export function useCardView(offered: () => readonly CardTextView[] | null) {
  const route = useRoute();
  const asked = computed(() => known(route.query.view) ?? "formatted");
  const go = (view: CardTextView | undefined) => { void navigateTo({ query: { ...route.query, view } }, { replace: true }); };
  const view = computed({
    get: () => { const o = offered(); return o ? cardViewShown(asked.value, o) : asked.value; },
    set: (v: CardTextView) => go(v === "formatted" ? undefined : v),
  });
  watch(() => { const o = offered(); return o && asked.value !== "formatted" && !o.includes(asked.value) ? true : false; }, (lost) => { if (lost) go(undefined); }, { immediate: true });
  return { view };
}
