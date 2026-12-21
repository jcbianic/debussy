// Read once per session, in the browser only, and once its page has named it (useCrumbName: it is then known to exist): the server draws the page's own crumbs and the browser takes the trail over without a mismatch, and a session that does not exist is never asked for.
export function useSessionHomeCrumbs(session: () => string) {
  const api = useCardsApi();
  const names = useCrumbNames();
  const known = () => (names.value[session()] ? session() : "");
  const { data } = useRead(() => `session-home-${known()}`, () => (known() ? api.home(known()) : Promise.resolve(null)), { server: false, watch: [known] });
  return computed(() => (known() ? sessionHomeCrumbs(data.value, names.value[known()] ?? known()) : undefined));
}
