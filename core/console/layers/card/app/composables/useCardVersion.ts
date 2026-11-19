// The version of a type the card's page shows: the one `?v=` asks for when the type has it, else the newest; choosing another writes it in the address (the entry replaced), so that a reload opens the same one.
export function useCardVersion(shelf: () => { versions: readonly { n: number }[] } | undefined) {
  const route = useRoute();
  const shown = computed(() => cardVersionShown(route.query.v, shelf()?.versions ?? []));
  /** Shows a version; the address keeps it. */
  const show = (n: number) => navigateTo({ query: { ...route.query, v: String(n) } }, { replace: true });
  return { shown, show };
}
