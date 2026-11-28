// The bar of the Library, for a page that is one of its views: its tabs, read from the router (the views declare themselves in their meta, naming no
// brick) in the reader's language, as `<BaseLibraryBar v-bind="bar.props.value" v-on="bar.on" />` takes them; `on` is what the bar emits, wired here
// once for the eight views (the slices that follow add to it, never to the pages).
export function useLibraryBar() {
  const links = useLibraryKinds();
  const props = computed(() => ({ tabs: links.value.map(({ to, label, apart }) => ({ to, label, apart })) }));
  const on: Record<string, (...args: never[]) => void> = {};
  return { props, on };
}
