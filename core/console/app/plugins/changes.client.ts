// Not on `/login`: the gateway refuses the stream until the Director is in. The feed starts from the mark the server's render was read at (useGateway), if it has one: a first mark that says the same wakes no read.
// What the render drew on answers of a moment ago, polled or not, the page reads again as soon as it is there, and nothing else (ADR 0126).
export default defineNuxtPlugin((nuxtApp) => {
  const router = useRouter();
  const rendered = useState<string | null>(RENDER_MARK, () => null).value, past = useState<string[]>(RENDER_PAST, () => []).value;
  if (rendered) LEDGER.seed(rendered);
  if (past.length) readRedrawn(past, new Promise<void>((there) => nuxtApp.hooks.hookOnce("app:suspense:resolve", () => void nextTick(there))));
  const open = streaming(LEDGER, () => new EventSource("/api/changes"), () => router.currentRoute.value.path !== "/login");
  router.afterEach(() => open());
  open();
});
