// The version of a type the card's page shows: the one `?v=` asks for when the type has it, else the newest known when the type was opened (pinned: a version that arrives is `fresh`, and moves nothing); choosing another writes it in the address (the entry replaced), so that a reload opens the same one. `scope` names what the pin belongs to (the card and its tab): another one starts afresh.
export function useCardVersion(shelf: () => { versions: readonly { n: number }[] } | undefined, scope: () => string = () => "") {
  const route = useRoute();
  const newest = () => shelf()?.versions.at(-1)?.n ?? 0;
  const known = ref(0);   // the newest version the page has shown or found at opening
  watch(scope, () => { known.value = newest(); }, { immediate: true });
  watch(newest, (n) => { if (!known.value) known.value = n; });
  const shown = computed(() => cardVersionShown(route.query.v, shelf()?.versions ?? [], known.value));
  watch(shown, (n) => { if (known.value && n > known.value) known.value = n; });
  const fresh = computed(() => cardVersionsFresh(shelf()?.versions ?? [], known.value));
  /** Shows a version; the address keeps it. */
  const show = (n: number) => navigateTo({ query: { ...route.query, v: String(n) } }, { replace: true });
  return { shown, fresh, show };
}
