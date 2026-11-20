// How the console reads the gateway: with the Director's session (ADR 0027). During SSR, the browser's cookie goes along
// (`useRequestFetch`); in the browser, a read refused because the session is over (401) leads back to the door, the page shown kept
// in `then`, rather than saying the same refusal on every tick. Each read, answered or not, also tells useReachable whether the server was reached. On /login, a 401 is a wrong key: the page says it. Every `use*Api`
// reads through it, never through `$fetch`.
export function useGateway(): typeof $fetch {
  if (import.meta.server) return useRequestFetch();
  const route = useRoute();
  const report = useReachableReport();   // each read says whether it reached the server: the curtain follows (useReachable)
  return $fetch.create({
    onRequestError() { report(true); },   // no answer at all
    onResponse({ response }) { report(isUnreachable(response)); },   // 502, 503, 504: the proxy has no server behind it
    onResponseError({ response }) {
      if (response.status === 401 && route.path !== "/login") navigateTo({ path: "/login", query: { then: route.fullPath } });
    },
  });
}
