// The browser's zone, given to the page once it is hydrated: never before, or the browser would draw what the server did not. The state
// is replaced only if it differs (one new render, reactive), and the cookie is written only if it differs, so the next visit's server
// rendering draws in the browser's zone from the start.
export default defineNuxtPlugin((nuxtApp) => {
  const apply = () => nuxtApp.runWithContext(() => {
    const live = localZone();
    const zone = useZone();
    const cookie = useZoneCookie();
    if (zone.value !== live) zone.value = live;
    if (cookie.value !== live) cookie.value = live;
  });
  nuxtApp.hook("app:mounted", () => {
    if (nuxtApp.isHydrating) nuxtApp.hooks.hookOnce("app:suspense:resolve", apply);   // mounted is not always hydrated
    else apply();
  });
});
