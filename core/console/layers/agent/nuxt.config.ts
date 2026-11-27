// The Agent brick in the console: a Nuxt layer. Its page is the orchestrator (the Agents page, /agents), its components
// (components/agent/) presenters, its composables the gateway's relay (/assignments), utils/assignments.ts its shapes. No CSS here: the look lives
// in the shell's app/assets/css/.
//
// The tab Missions of the Observabilité page was called Affectations before card 89: its URL (`/observability/assignments`), the command
// ids and the types keep the old word.
//
// The agents' page was the Organisation page (`/organisation`, `/organisation/<id>`): the old address is permanent, in both ways it can be reached.
// The server's `routeRules` (a 301, query kept; the hash stays with the browser) for a page asked from outside; routes with no page, which send on
// by name and keep the query and the hash, for the browser's own navigation (a `?then=/organisation/x` after the Director's login), which
// does not read `routeRules`. A name, not a function, which Nuxt cannot write into its generated router.
export default defineNuxtConfig({
  // Its messages: i18n/locales/{fr,en}.json, every key under `agent.` (ADR 0082). The shell's module merges them with the others'.
  i18n: { locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }] },
  routeRules: {
    "/organisation": { redirect: { to: "/agents", statusCode: 301 } },
    "/organisation/**": { redirect: { to: "/agents/**", statusCode: 301 } },
  },
  hooks: {
    "pages:extend"(pages) {
      pages.push({ name: "organisation-legacy", path: "/organisation", redirect: { name: "agents" } });
      pages.push({ name: "organisation-legacy-id", path: "/organisation/:id", redirect: { name: "agents-id" } });
    },
  },
});
