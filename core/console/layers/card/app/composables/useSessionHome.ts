// Read once per session: by the server with its page, by the browser once the page has named it (useCrumbName). It is then known to exist, and its trail is drawn: one that does not exist is no one's.
export function useSessionHomeCrumbs(session: () => string, server: boolean = import.meta.server) {
  const api = useCardsApi();
  const names = useCrumbNames();
  const name = () => names.value[session()];
  const asked = () => (server || name() ? session() : "");
  const { data } = useRead(() => `session-home-${asked()}`, () => (asked() ? api.home(asked()).catch(() => null) : Promise.resolve(null)), { server: !!session(), watch: [asked] });
  return computed(() => (name() ? sessionHomeCrumbs(data.value, name()!) : undefined));
}
