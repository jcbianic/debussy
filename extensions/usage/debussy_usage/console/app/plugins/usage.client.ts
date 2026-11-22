// The usage layer's plugin (ADR 0085): once the page is mounted, and only if the gateway says the extension is loaded
// (`GET /limits`), it hears the clicks, the Director's gestures, the pages they visit and the commands they run, and sends them in
// batches to `POST /usage/events`. Nothing it reads is a text, a coordinate or a parameter; what it sends goes only to the console's origin.
type Limits = { extensions?: Record<string, Record<string, number>> };

export default defineNuxtPlugin((nuxtApp) => {
  const gateway = useGateway();
  const router = useRouter();
  nuxtApp.hook("app:mounted", async () => {
    const mine = (await gateway<Limits>("/api/limits").catch(() => null))?.extensions?.usage;
    if (!mine?.batch_events || !mine.batch_bytes) return;   // not loaded, or at fault: nothing is placed
    const batch = usageBatch(
      (body, keepalive) => gateway("/api/usage/events", { method: "POST", body, headers: { "content-type": "application/json" }, keepalive }),
      { batch_events: mine.batch_events, batch_bytes: mine.batch_bytes },
    );
    const active = usageActive();
    const merged = usageMerger();
    const page = () => usageWord(router.currentRoute.value.name);
    const visible = () => document.visibilityState === "visible";
    const leave = (name: string) => batch.add({
      type: "visit", page: name, active_ms: Math.min(active.take(), 86_400_000), width: usageWidth(window.innerWidth),
      rail: usageRail(document), lang: usageLang(document.documentElement),
    });

    document.addEventListener("click", (e) => {
      const click = usageClick(e.target, page());
      if (click && !merged(e.target, Date.now())) batch.add(click);
    }, { capture: true });
    for (const gesture of ["pointerdown", "keydown", "wheel", "scroll", "touchstart"]) {
      document.addEventListener(gesture, () => active.gesture(Date.now(), visible()), { capture: true, passive: true });
    }
    document.addEventListener("visibilitychange", () => { if (!visible()) active.hidden(); });
    router.afterEach((to, from) => { if (to.path !== from.path && from.name) leave(usageWord(from.name)); });
    window.addEventListener("pagehide", () => { leave(page()); batch.flush(true); });
    onConsoleEvent((e) => {
      if (e.type === "command") batch.add({ type: "command", page: page(), id: usageCommandId(e.id, (path) => router.resolve(path)), via: e.via });
    });
  });
});
