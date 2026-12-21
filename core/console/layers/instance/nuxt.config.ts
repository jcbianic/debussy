// a Nuxt layer, like a brick, without being one (ADR 0015)
export default defineNuxtConfig({
  i18n: { locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }] },
  hooks: {
    "pages:extend"(pages) {
      pages.push({ name: "library-palettes-legacy", path: "/library/palettes", redirect: { name: "library-skins" } });
    },
  },
});
