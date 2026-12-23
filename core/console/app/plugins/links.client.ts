// A page is fetched as soon as the reader comes to a link to it (the pointer, the focus, a finger), by one listener of the document for all its links. `link:prefetch` says the address:
// what else a page needs before it is asked for hooks it.
export default defineNuxtPlugin((nuxtApp) => {
  const router = useRouter();
  const sparing = () => { const net = (navigator as { connection?: { saveData?: boolean; effectiveType?: string } }).connection; return net?.saveData || net?.effectiveType?.includes("2g"); };
  const ahead = pointed(router, (to) => {
    if (sparing()) return;
    void nuxtApp.callHook("link:prefetch", to);
    void preloadRouteComponents(to, router);
  });
  for (const come of ["pointerover", "focusin", "pointerdown"]) document.addEventListener(come, ahead, { capture: true, passive: true });
});
