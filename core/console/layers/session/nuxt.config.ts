// The console's Session brick: a Nuxt layer (registered on its own, like every folder of layers/). Its pages are the orchestrators,
// its components (components/session/) presenters, its composables the deep modules that speak to the gateway, utils/sessions.ts its
// pure model. It carries no CSS: the look lives in the shell's app/assets/css/.
//
// The sessions moved under Observabilité (`/observability/sessions`): the old address, `/sessions` and `/sessions/<key>`, are routes
// with no page that send on to the new ones by name, which keeps the query, the hash and the key. Routes, not a `routeRules` redirect:
// that one is the server's, and the browser's own navigation (the return of the Director's login, `?then=/sessions/x`) would not read
// it; and a name, not a function, which Nuxt cannot write into its generated router.
export default defineNuxtConfig({
  // Its messages: i18n/locales/{fr,en}.json, every key under `session.` (ADR 0082). The shell's module merges them with the others'.
  i18n: { locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }] },
  hooks: {
    "pages:extend"(pages) {
      pages.push({ name: "sessions-legacy", path: "/sessions", redirect: { name: "observability-sessions" } });
      pages.push({ name: "sessions-legacy-key", path: "/sessions/:key(.*)", redirect: { name: "observability-sessions-key" } });
    },
  },
});
