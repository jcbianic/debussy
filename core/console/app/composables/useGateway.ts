<<<<<<< HEAD
// How the console reads the gateway: with the Director's session (ADR 0027). During SSR, the browser's cookie goes along (`useRequestFetch`).
// In the browser, a 401 leads back to the door, the page shown kept in `then`, rather than saying the same refusal on every tick; on /login it is a wrong key: the page says it.
// Each read, answered or not, also tells useReachable whether the server was reached.
=======
// How the console reads the gateway: with the Director's session (ADR 0027). During SSR, the browser's cookie goes along
// (`useRequestFetch`); in the browser, a read refused because the session is over (401) leads back to the door, the page shown kept
// in `then`, rather than saying the same refusal on every tick. Each read, answered or not, also tells useReachable whether the server was reached. On /login, a 401 is a wrong key: the page says it. Every `use*Api`
// reads through it, never through `$fetch`. On the server, it keeps the mark the gateway says each read was made at (`renderMark`): the
// browser's feed of the ledger starts from it (plugins/changes.client.ts), so the stream's first mark wakes no read when nothing moved; a
// read answered without one (a gateway restarting, its watch not read yet) or not answered leaves the render at none. A caller's own hooks
// are kept, after this one.
>>>>>>> 8df99581 (Seed the console's ledger feed with the mark its server render read at)
export function useGateway(): typeof $fetch {
  if (import.meta.server) {
    const fetch = useRequestFetch();
    const mark = useState<string | null>(RENDER_MARK, () => null);
    const said = (at: string | null) => { mark.value = renderMark(mark.value, at ?? ""); };
    const first = (mine: unknown, theirs: unknown) => [mine, theirs].flat().filter(Boolean) as never;   // ofetch takes a hook or a list
    return ((url: string, opts: Record<string, unknown> = {}) => fetch(url, {
      ...opts,
      onResponse: first(({ response }: { response: Response }) => said(response.headers.get("x-debussy-mark")), opts.onResponse),
      onRequestError: first(() => said(null), opts.onRequestError),
    })) as typeof $fetch;
  }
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
