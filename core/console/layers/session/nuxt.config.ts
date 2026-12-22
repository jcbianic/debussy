// a name, not a function, which Nuxt cannot write into its generated router
export default defineNuxtConfig({
  i18n: { locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }] },
  hooks: {
    "pages:extend"(pages) {
      pages.push({ name: "sessions-legacy", path: "/sessions", redirect: { name: "observability-sessions" } });
      pages.push({ name: "sessions-legacy-key", path: "/sessions/:key(.*)", redirect: { name: "observability-sessions-key" } });
    },
  },
});
