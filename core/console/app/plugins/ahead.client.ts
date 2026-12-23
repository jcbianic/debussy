// A page is asked for before the reader follows a link to it: its code once he reaches the link, then what it declares it reads (its meta's `reads`, `readAhead`) once he rests on it or
// presses it (`askedAhead`); and at the latest when he goes there, whatever leads him (a key, the palette, `navigateTo`), while its code comes.
import type { RouteLocationNormalized, RouteLocationResolved } from "vue-router";

export default defineNuxtPlugin((nuxtApp) => {
  const router = useRouter();
  const ask = (to: RouteLocationNormalized | RouteLocationResolved, how: Parameters<typeof askedAhead>[0]) => nuxtApp.runWithContext(() => {
    const { code, reads } = askedAhead(how, sparingData((navigator as { connection?: { saveData?: boolean; effectiveType?: string } }).connection), () => to.meta.reads?.(to) ?? []);
    if (code) void preloadRouteComponents(to, router);
    readAhead(reads);
  });
  pointing(document, (link, how) => {
    const to = pageOf(router, link);
    if (to) ask(to, how);
  });
  router.beforeEach((to) => ask(to, "gone"));   // after the door's (Nuxt's own guard, made first): a page refused asks nothing
});
