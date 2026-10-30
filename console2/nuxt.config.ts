// Prototype de la console Debussy : Nuxt 4 + Nuxt UI, données simulées (server/api).
export default defineNuxtConfig({
  compatibilityDate: "2026-10-01",
  modules: ["@nuxt/ui", "@nuxt/fonts"],
  css: ["~/assets/css/main.css", "~/assets/css/skins.css", "~/assets/css/releases.css"],
  colorMode: { preference: "system", fallback: "light", classSuffix: "" },
  // Le superviseur (src/supervisor) choisit le dossier de sortie : chaque release est autonome.
  nitro: { output: { dir: process.env.CONSOLE_OUTPUT_DIR ?? ".output" } },
  // coreUrl : le cœur à qui la console parle (127.0.0.1 obligatoire). Absente = données simulées.
  runtimeConfig: { coreUrl: process.env.CONSOLE_CORE_URL ?? "", public: { buildId: process.env.CONSOLE_BUILD_ID ?? "dev" } },
  alias: { "@contract": new URL("contract/contract.ts", import.meta.url).pathname },
  fonts: {
    families: [
      { name: "Schibsted Grotesk", provider: "google", weights: [400, 500, 600, 700] },
      { name: "JetBrains Mono", provider: "google", weights: [400, 500, 600] },
      { name: "Newsreader", provider: "google", weights: [400, 500, 600], styles: ["normal", "italic"] },
    ],
  },
  app: { head: { title: "Debussy", htmlAttrs: { lang: "fr" } } },
  // Chaque release a son propre dossier de travail : un build ne touche jamais ce qui sert.
  buildDir: process.env.CONSOLE_BUILD_DIR ?? ".nuxt",
  devtools: { enabled: false },
});
