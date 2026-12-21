// Not on `/login`: the gateway refuses the stream until the Director is in. The browser reopens a lost stream by itself; one it refused it gives up, so it is reopened after `AGAIN_MS`.
const AGAIN_MS = 5000;

export default defineNuxtPlugin(() => {
  const router = useRouter();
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
