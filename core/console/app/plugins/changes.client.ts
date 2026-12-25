// Not on `/login`: the gateway refuses the stream until the Director is in. The feed starts from the mark the server's render was read at (useGateway), if it has one: a first mark that says the same wakes no read.
// What the render drew on answers of a moment ago, polled or not, the page reads again as soon as it is there, and nothing else (ADR 0126). But one the browser takes from its own copy of it
// (Back, a tab it had put to sleep, a session it restores) is as old as that copy: it reads again all its server drew, what it was refused too.
export default defineNuxtPlugin((nuxtApp) => {
  const router = useRouter();
  const rendered = useState<string | null>(RENDER_MARK, () => null).value, past = useState<string[]>(RENDER_PAST, () => []).value;
  const { data, _errors: refused } = nuxtApp.payload, came = performance.getEntriesByType("navigation")[0] as PerformanceNavigationTiming | undefined;
  const copied = came?.type === "back_forward" && !(came.transferSize > 300);   // 300: the headers alone. Back to a page reached inside the console finds no copy of it: its server has just drawn it
  const old = copied ? Object.keys({ ...data, ...refused }).filter((key) => data[key] !== undefined || refused[key]) : past;   // what it drew without an answer, the page asks by itself
  if (rendered) LEDGER.seed(rendered);
  if (old.length) readRedrawn(old, new Promise<void>((there) => nuxtApp.hooks.hookOnce("app:suspense:resolve", () => void nextTick(there))));
  const open = streaming(LEDGER, () => new EventSource("/api/changes"), () => router.currentRoute.value.path !== "/login");
  router.afterEach(() => open());
  open();
});
