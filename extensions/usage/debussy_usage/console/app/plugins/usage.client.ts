// The usage layer's plugin (ADR 0086): once the page is mounted, and only if the gateway says the extension is loaded
// (`GET /limits`), it hears the clicks, the Director's gestures, the pages they visit and the commands they run, and sends them in
// batches to `POST /usage/events`. At a page's end it also says how deep the page was read, which folds were seen, and the drafts that were not closed. Nothing it reads is a text, a coordinate or a parameter; what it sends goes only to the console's origin.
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
    const depth = usageDepth();
    const blocks = usageBlocks();
    const drafts = usageDrafts((d) => batch.add(d));
    const folds = new Map<Element, string>();      // the folds of the page, by element, and their name
    const showing = new Map<Element, IntersectionObserverEntry>();
    const carried = new Set<Element>();            // the folds of the page that was left, until the DOM says which of them stay
    const main = () => document.getElementById("main");
    const measure = () => {
      const m = main();
      const el = m && m.scrollHeight > m.clientHeight + 1 ? m : (document.scrollingElement ?? document.documentElement);
      depth.see(el.scrollTop, el.scrollHeight, el.clientHeight);
    };
    const refresh = (el: Element, at: number) => {
      const entry = showing.get(el);
      // A fold peeked from the folded rail is read in the rail's popover: its section stays hidden, so no intersection says it.
      const seen = el.hasAttribute("data-peeked") ? visible() : !!entry && usageFoldSeen(entry, el.hasAttribute("data-open"), visible());
      blocks.seen(folds.get(el) ?? "", seen, at);
    };
    const seeing = new IntersectionObserver((list) => { for (const e of list) { showing.set(e.target, e); refresh(e.target, Date.now()); } }, { threshold: [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1] });
    const scan = () => {
      const now = Date.now();
      const here = new Set(main()?.querySelectorAll(".fold[data-test]") ?? []);
      for (const el of here) if (!folds.has(el)) { folds.set(el, el.getAttribute("data-test") ?? ""); blocks.present(folds.get(el)!); seeing.observe(el); }
      for (const [el, name] of [...folds]) {
        if (here.has(el)) continue;
        blocks.seen(name, false, now); seeing.unobserve(el); showing.delete(el); folds.delete(el);
        // A fold of the page that was left is not one of this page, unless this page has one of that name.
        if (carried.delete(el) && ![...folds.values()].includes(name)) blocks.forget(name);
      }
      for (const el of folds.keys()) refresh(el, now);
      measure();
    };
    const watched = main();
    if (watched) new MutationObserver(scan).observe(watched, { childList: true, subtree: true, attributes: true, attributeFilter: ["data-open", "data-peeked"] });
    scan();
    const leave = (name: string) => {
      drafts.end();
      measure();
      const now = Date.now();
      batch.add({
        type: "visit", page: name, active_ms: Math.min(active.take(), 86_400_000), width: usageWidth(window.innerWidth),
        rail: usageRail(document), lang: usageLang(document.documentElement), depth: depth.take(), blocks: blocks.take(now),
      });
      carried.clear();
      for (const [el, name] of folds) { carried.add(el); blocks.present(name); }   // the folds that stay are on the next page too; `scan` forgets those that leave
      scan();
    };

    document.addEventListener("click", (e) => {
      const click = usageClick(e.target, page());
      if (click && !merged(e.target, Date.now())) batch.add(click);
    }, { capture: true });
    for (const gesture of ["pointerdown", "keydown", "wheel", "scroll", "touchstart"]) {
      document.addEventListener(gesture, () => active.gesture(Date.now(), visible()), { capture: true, passive: true });
    }
    document.addEventListener("scroll", measure, { capture: true, passive: true });
    document.addEventListener("input", (e) => { const field = usageDraftField(e.target, page()); if (field) drafts.input(field, Date.now()); }, { capture: true });
    document.addEventListener("focusin", (e) => { if (e.target) drafts.focus(e.target, Date.now()); }, { capture: true });
    document.addEventListener("submit", (e) => { if (e.target) drafts.submit(e.target); }, { capture: true });
    document.addEventListener("visibilitychange", () => { if (!visible()) active.hidden(); for (const el of folds.keys()) refresh(el, Date.now()); });
    router.afterEach((to, from) => { if (to.path !== from.path && from.name) leave(usageWord(from.name)); });
    window.addEventListener("pagehide", () => { leave(page()); batch.flush(true); });
    onConsoleEvent((e) => {
      if (e.type === "command") batch.add({ type: "command", page: page(), id: usageCommandId(e.id, (path) => router.resolve(path)), via: e.via });
      else drafts.compose(e.surface, e.outcome, e.files, Date.now());
    });
  });
});
