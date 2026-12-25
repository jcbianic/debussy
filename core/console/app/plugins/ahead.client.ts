// A page is asked for before the reader follows a link to it: its code once he reaches the link, then what it declares it reads (its meta's `reads`, `readAhead`) once he rests on it or
// presses it (`askedAhead`); and at the latest when he goes there, whatever leads him (a key, the palette, `navigateTo`), while its code comes. What the console writes with, its style's
// fonts and that of a document, is there in each weight once the browser is idle: the first page that needs one would be drawn in the system's face, then all of it again.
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
  onNuxtReady(() => {
    if (sparing()) return;
    const style = getComputedStyle(document.documentElement);
    for (const face of ["ui", "display", "mono", "read"]) for (const weight of [400, 500, 600, 700]) void document.fonts.load(`${weight} 1em ${style.getPropertyValue(`--sk-font-${face}`)}`);
  });
});
