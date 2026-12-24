// The reader finds a page where he had scrolled it: the router puts him back there when he returns to it (Back, Forward), and when he loads it anew (a reload,
// the console's own after an update). Its long lists are drawn down to that place first (utils/fromTop.ts), or a page still too short would leave him at its end.
// The browser's own ways through the whole page (End, its search, a print) find them whole.
export default defineNuxtPlugin((nuxtApp) => {
  wholeOnDemand(window);
  // A page loaded anew: the browser scrolls it before it is live, then the router would bring it to its top, for it keeps no place of a page the browser scrolls, and
  // writes the others' too late for a reload. It goes where `history.state` says; here, as far as the server drew.
  const left = history.state?.scroll as { left: number; top: number } | null | undefined;
  window.addEventListener("beforeunload", () => history.replaceState({ ...history.state, scroll: { left: window.scrollX, top: window.scrollY } }, ""));
  if (left) nuxtApp.hooks.hookOnce("app:suspense:resolve", () => void nextTick(async () => {
    const { scrollHeight, clientHeight } = document.documentElement, end = scrollHeight - clientHeight;
    if (left.top <= end || window.scrollY < end - 1) return;   // he is there, or has scrolled since
    await listsDrawnTo(left.top);
    window.scrollTo(left);
  }));
  // Once the app is mounted: Nuxt gives the router its own scroll before.
  nuxtApp.hook("app:mounted", () => {
    const { options } = useRouter();
    const scroll = options.scrollBehavior;
    options.scrollBehavior = async (to, from, left) => {
      const place = await scroll?.(to, from, left);
      if (place && left) await listsDrawnTo(left.top);
      return place;
    };
  });
});
