// A page is asked for before the reader follows a link to it: its code once he reaches the link, then what it declares it reads (its meta's `reads`, `readAhead`) once he rests on it or
// presses it (`askedAhead`); and at the latest when he goes there, whatever leads him (a key, the palette, `navigateTo`), while its code comes. The font a document is read in is asked
// for once the browser is idle: the first one opened would be drawn in the system's face, then all of it again.
import type { RouteLocationNormalized, RouteLocationResolved } from "vue-router";

export default defineNuxtPlugin((nuxtApp) => {
  const router = useRouter();
  const sparing = () => sparingData((navigator as { connection?: { saveData?: boolean; effectiveType?: string } }).connection);
  const ask = (to: RouteLocationNormalized | RouteLocationResolved, how: Parameters<typeof askedAhead>[0]) => nuxtApp.runWithContext(() => {
    const { code, reads } = askedAhead(how, sparing(), () => to.meta.reads?.(to) ?? []);
    if (code) void preloadRouteComponents(to, router);
    readAhead(reads);
  });
  pointing(document, (link, how) => {
    const to = pageOf(router, link);
    if (to) ask(to, how);
  });
  router.beforeEach((to) => ask(to, "gone"));   // after the door's (Nuxt's own guard, made first): a page refused asks nothing
  onNuxtReady(() => { if (!sparing()) for (const weight of [400, 600]) void document.fonts.load(`${weight} 1em "${READING_FONT}"`); });
});
