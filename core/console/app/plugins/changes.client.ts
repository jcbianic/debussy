// The gateway's stream of the ledger's moves (`/api/changes`, ADR 0087), opened once for the console in the browser: what it says feeds
// `LEDGER` (utils/polling.ts), which every read of the ledger hears; while it is closed, they read on their period as before. Not on the
// door (`/login`): the gateway refuses it until the Director is in, and the browser would say so in its console; the first page after
// it opens it. The browser opens a lost stream again by itself (after the `retry` the gateway says); one it refused (the session over,
// a gateway down at start) it gives up, and the plugin opens it again after `AGAIN_MS`, or at the next page. The feed starts from the mark
// the server's render was read at (useGateway), if it has one: a first mark that says the same wakes no read.
const AGAIN_MS = 5000;

export default defineNuxtPlugin(() => {
  const router = useRouter();
  const rendered = useState<string | null>(RENDER_MARK, () => null).value;
  if (rendered) LEDGER.seed(rendered);
  let source: EventSource | null = null;
  const open = () => {
    if (source || router.currentRoute.value.path === "/login") return;
    const s = (source = new EventSource("/api/changes"));
    s.onmessage = (e: MessageEvent<string>) => LEDGER.said(e.data);
    s.onerror = () => {
      LEDGER.lost();
      if (s.readyState !== EventSource.CLOSED) return;
      source = null;
      setTimeout(open, AGAIN_MS);
    };
  };
  router.afterEach(() => open());
  open();
});
