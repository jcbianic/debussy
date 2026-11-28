// The relay of /api/** to the gateway. A route of its own, not a `routeRules` proxy: Nitro mounts the route rules before
// `server/middleware`, so a proxy rule answers before the Host and Origin check (`server/middleware/hub.ts`) is ever asked.
// Here the middleware has already run; the route only relays, with no rule of the domain.
export default defineEventHandler((event) => {
  const { coreUrl } = useRuntimeConfig();
  return proxyRequest(event, `${coreUrl}${event.path.slice("/api".length)}`);
});
