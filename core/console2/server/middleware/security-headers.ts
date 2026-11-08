// En-têtes de la v1 (bin/console, send) : nosniff et pas de Referer partout ; pas de cache pour l'API.
// (La CSP de la v1 n'est pas reprise : le rendu de Nuxt a besoin de scripts et de styles en ligne.)
export default defineEventHandler((event) => {
  setResponseHeader(event, "x-content-type-options", "nosniff");
  setResponseHeader(event, "referrer-policy", "no-referrer");
  const path = event.path.split("?")[0] ?? "";
  if ((path === "/api" || path.startsWith("/api/")) && !event.node.res.hasHeader("cache-control")) setResponseHeader(event, "cache-control", "no-store");
});
