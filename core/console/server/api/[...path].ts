// A route of its own, not a `routeRules` proxy: Nitro mounts the route rules before `server/middleware`, so a proxy rule would answer before the Host
// and Origin check (`server/middleware/hub.ts`). Here the middleware has already run; the route only relays.
export default defineEventHandler((event) => {
  const { coreUrl } = useRuntimeConfig();
  return proxyRequest(event, `${coreUrl}${event.path.slice("/api".length)}`);
});
