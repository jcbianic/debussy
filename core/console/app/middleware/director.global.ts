// The Director's badge (ADR 0027, 0107): the gateway answers only whoever presents one, in the cookie it set. Before drawing a page, the console asks
// the gateway whether this browser has one (the first page on the server, which the browser then hydrates without asking again); if not, it goes to
// /login, the page asked for kept in `then`. A gateway that does not answer lets the page draw itself, and say so. On the server's first page the answer is plugins/first.server.ts's, kept in `useState`: not asked twice.
// In the browser a page is not made to wait for that question once it was answered yes: a click would do nothing until a loaded gateway spoke. A badge lost since is
// told by the first read it is refused (useGateway leads a 401 to the door), and the door forgets the answer: past it, the gateway is asked again.
import type { Schemas } from "~/utils/gateway.gen";

export default defineNuxtRouteMiddleware(async (to, from) => {
  const asked = useState<Schemas["Director"] | null>("director", () => null);
  if (to.path === "/login" || to.path === "/welcome") {   // the door, and the invitation that leads past it (ADR 0107)
    if (import.meta.client) asked.value = null;
    return;
  }
  if (import.meta.client) useAskedPage().value = to.fullPath;
  if (from.name && to.hash !== from.hash && to.path === from.path && JSON.stringify(to.query) === JSON.stringify(from.query)) return;
  if (import.meta.server && !useRequestEvent()?.node.req.socket?.remoteAddress) return;   // the console draws a page for itself, to be warm (server/utils/warm.ts): it has no badge, and nobody reads the page
  const nuxtApp = useNuxtApp();
  if (import.meta.client && nuxtApp.isHydrating && nuxtApp.payload.serverRendered) return;   // the server asked already: hydrate at once
  const known = asked.value && (import.meta.server || asked.value.director) ? asked.value : await useRequestFetch()<Schemas["Director"]>("/api/director").catch(() => null);
  if (import.meta.client) asked.value = known;
  if (known && !known.director) return navigateTo({ path: "/login", query: to.fullPath === "/" ? {} : { then: to.fullPath } });
});
