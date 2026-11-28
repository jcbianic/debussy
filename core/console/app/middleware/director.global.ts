// The Director's badge (ADR 0027, 0103): the gateway answers only whoever presents one, in the cookie it set. Before drawing a page, the
// console asks the gateway whether this browser has one (the first page on the server, which the browser then hydrates without asking
// again); if not, it goes to /login, the page asked for kept in `then`. A gateway that does not answer lets the page draw itself, and
// say so. On the server's first page the answer is the one the language plugin already asked for (kept in `useState`): not asked twice.
import type { Schemas } from "~/utils/gateway.gen";

export default defineNuxtRouteMiddleware(async (to, from) => {
  if (to.path === "/login" || to.path === "/welcome") return;   // the door, and the invitation that leads past it (ADR 0103)
  if (from.name && to.hash !== from.hash && to.path === from.path && JSON.stringify(to.query) === JSON.stringify(from.query)) return;   // only the #hash changed (a section of the page): same session
  const nuxtApp = useNuxtApp();
  if (import.meta.client && nuxtApp.isHydrating && nuxtApp.payload.serverRendered) return;   // the server asked already: hydrate at once
  const asked = useState<Schemas["Director"] | null>("director", () => null);
  const known = import.meta.server && asked.value ? asked.value : await useRequestFetch()<Schemas["Director"]>("/api/director").catch(() => null);
  if (known && !known.director) return navigateTo({ path: "/login", query: to.fullPath === "/" ? {} : { then: to.fullPath } });
});
