// A route of its own, not a `routeRules` proxy: Nitro mounts the route rules before `server/middleware`, so a proxy rule would answer before the Host
// and Origin check (`server/middleware/hub.ts`). Here the middleware has already run; the route only relays. An act goes to its end, watched or not.
import { whileWatched } from "../utils/watched.ts";

export default defineEventHandler((event) => {
  const { coreUrl } = useRuntimeConfig();
  const url = `${coreUrl}${event.path.slice("/api".length)}`;
  return event.method === "GET" ? whileWatched(event.node.res, (signal) => proxyRequest(event, url, { fetchOptions: { signal } })) : proxyRequest(event, url);
});
