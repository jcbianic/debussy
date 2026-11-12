// The console's Session brick: a Nuxt layer (registered on its own, like every folder of layers/). Its pages are the orchestrators,
// its components (components/session/) presenters, its composables the deep modules that speak to the gateway, utils/sessions.ts its
// pure model. It carries no CSS: the look lives in the shell's app/assets/css/.
//
// The sessions moved under Observabilité (`/observability/sessions`): the old address, `/sessions` and below it, is a route with no
// page that sends on to the new one, query and hash kept. A route, not a `routeRules` redirect: that one is the server's, and the
// browser's own navigation (the return of the Director's login, `?then=/sessions/x`) would not read it.
export default defineNuxtConfig({
  hooks: {
    "pages:extend"(pages) {
      const redirect = (to: { params: Record<string, string | string[]>; query: unknown; hash: string }) => {
        const rest = [to.params.rest ?? []].flat().map(encodeURIComponent).join("/");
        return { path: `/observability/sessions${rest ? `/${rest}` : ""}`, query: to.query, hash: to.hash };
      };
      pages.push({ name: "sessions-legacy", path: "/sessions/:rest(.*)*", redirect } as never);
    },
  },
});
