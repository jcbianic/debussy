// How the console reads the gateway: with the Director's session (ADR 0027). During SSR, the browser's cookie goes along (`useServerFetch`).
// In the browser, a 401 leads back to the door, the page asked for kept in `then`, rather than saying the same refusal on every tick; on /login it is a wrong key: the page says it.
// A write that succeeded is an act of the tab (`LEDGER.acted`), which left the ledger at the mark its answer says: the answers kept from before are read again before a page draws them (useRead). Each read, answered or not, also tells useReachable whether the server was reached. On the server it keeps the mark the gateway says each
// read was made at (`renderMark`): the browser's feed of the ledger starts from it (plugins/changes.client.ts), so the stream's first mark
// wakes no read when nothing moved. A caller's own hooks are kept, after this one.
export function useGateway(): typeof $fetch {
  if (import.meta.server) {
    const mark = useState<string | null>(RENDER_MARK, () => null);
    return sayingMark(useServerFetch(), (at) => { mark.value = renderMark(mark.value, at); });
  }
  const { currentRoute } = useRouter();   // the page asked for, not the one still shown while it reads (useRoute)
  const asked = useAskedPage();
  const report = useReachableReport();   // each read says whether it reached the server: the curtain follows (useReachable)
  return $fetch.create({
    cache: "no-cache",   // on Back, until the page has loaded, the browser answers with the copy it keeps of an address, however old; not `no-store`: a write would leave it that copy (the Director's image)
    onRequestError() { report(true); },   // no answer at all
    onResponse({ response, options }) {
      report(isUnreachable(response));   // 502, 503, 504: the proxy has no server behind it
      if (response.ok && !["GET", "HEAD"].includes(options.method ?? "GET")) LEDGER.acted(response.headers.get("x-debussy-mark") ?? "");
    },
    onResponseError({ response }) {
      if (response.status === 401 && currentRoute.value.path !== "/login") navigateTo({ path: "/login", query: { then: asked.value || currentRoute.value.fullPath } });
    },
  });
}

/** The page last asked for, said by the middleware before the page is there: a read of the page still shown may be refused meanwhile. */
export const useAskedPage = () => useState<string>("asked-page", () => "");

/** The gateway, as the server that draws a page asks it (utils/serverRead.ts), for the reader whose request it answers: their cookie, and whether they are at the hub (server/middleware/hub.ts). */
export function useServerFetch(): typeof $fetch {
  return readsGateway($fetch, (useRuntimeConfig() as { coreUrl?: string }).coreUrl!, useRequestHeaders(["cookie", "x-debussy-at-hub"]));
}
