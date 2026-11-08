// La console de Debussy : Nuxt 4 + Nuxt UI, les skins de la console V2. Elle ne fait que relayer la passerelle
// (/api/** -> CONSOLE_CORE_URL, lu au build), sans règle métier.
const core = process.env.CONSOLE_CORE_URL ?? "http://127.0.0.1:3151";

export default defineNuxtConfig({
  compatibilityDate: "2026-10-01",
  modules: ["@nuxt/ui", "@nuxt/fonts"],
  css: ["~/assets/css/main.css"],
  colorMode: { preference: "system", fallback: "light", classSuffix: "" },
  routeRules: { "/api/**": { proxy: `${core}/**` } },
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
