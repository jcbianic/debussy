// The Director's key (ADR 0023): the gateway answers only whoever presents it, in the cookie it set. Before drawing a page, the
// console asks the gateway whether this browser presents it; if not, it goes to /login, the page asked for kept in `then`. A gateway
// that does not answer lets the page draw itself, and say so.
import type { Schemas } from "~/utils/gateway.gen";

export default defineNuxtRouteMiddleware(async (to) => {
  if (to.path === "/login") return;
  const known = await useRequestFetch()<Schemas["Director"]>("/api/director").catch(() => null);
  if (known && !known.director) return navigateTo({ path: "/login", query: to.fullPath === "/" ? {} : { then: to.fullPath } });
});
