// the URLs, command ids and types keep the old words: the Missions tab was Affectations (`/observability/assignments`)
// the agents' page was Organisation (`/organisation`): the old address is permanent, a 301 in `routeRules` (query kept) for a page asked from outside
// and routes with no page that send on by name and keep the query and the hash, for the browser's own navigation (a `?then=/organisation/x` after login), which does not read `routeRules`; a name, not a function, which Nuxt cannot write into its generated router
export default defineNuxtConfig({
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
