// La console de Debussy : Nuxt 4 + Nuxt UI, les skins de la console V2. Elle ne fait que relayer la passerelle
// (/api/** -> CONSOLE_CORE_URL, lu au build), sans règle métier.
// app/ est la coque (layout, barre, en-tête, composants de base, thème) ; chaque brique est une couche Nuxt dans layers/<brique>/,
// enregistrée d'elle-même (layers/session/ aujourd'hui).
const core = process.env.CONSOLE_CORE_URL ?? "http://127.0.0.1:3151";

export default defineNuxtConfig({
  compatibilityDate: "2026-10-01",
  modules: ["@nuxt/ui", "@nuxt/fonts", "@nuxt/eslint"],
  // ESLint (eslint.config.mjs) connaît ainsi les auto-imports et les couches ; aucune règle de mise en forme.
  eslint: { config: { stylistic: false } },
  css: ["~/assets/css/main.css"],
  colorMode: { preference: "system", fallback: "light", classSuffix: "" },
  routeRules: { "/api/**": { proxy: `${core}/**` } },
  icon: {
    // Pas sous /api : tout /api/** est relayé à la passerelle, qui ne sert pas d'icônes.
    localApiEndpoint: "/_nuxt_icon",
    // Les icônes de la coque et des briques partent dans le bundle, y compris celles nommées dans un .ts (l'entrée de navigation d'une brique).
    clientBundle: { scan: { globInclude: ["app/**/*.{vue,ts}"] } },
  },
  fonts: {
    families: [
      { name: "Schibsted Grotesk", provider: "google", weights: [400, 500, 600, 700] },
      { name: "JetBrains Mono", provider: "google", weights: [400, 500, 600] },
      { name: "Newsreader", provider: "google", weights: [400, 500, 600], styles: ["normal", "italic"] },
    ],
  },
  app: { head: { title: "Debussy", htmlAttrs: { lang: "fr" }, link: [{ rel: "icon", type: "image/svg+xml", href: "/debussy.svg" }] } },
  devtools: { enabled: false },
});
