// Debussy's console: Nuxt 4 + Nuxt UI, the palettes and styles of the V2 console. It only relays the gateway
// (/api/** -> CONSOLE_CORE_URL, read at build), with no business rule.
// app/ is the shell (layout, sidebar, header, base components, theme); each brick is a Nuxt layer in layers/<brick>/,
// registered on its own (layers/session/ today).
import { delimiter } from "node:path";

const core = process.env.CONSOLE_CORE_URL ?? "http://127.0.0.1:3151";

export default defineNuxtConfig({
  // The console layers of the extensions the instance turns on: `debussy start` computes them (core/cli/debussy_cli/stack.py) and hands
  // them over by the environment, never named here (ADR 0057, D10). None: the console is the one of Debussy alone.
  extends: (process.env.DEBUSSY_CONSOLE_LAYERS ?? "").split(delimiter).filter(Boolean),
  compatibilityDate: "2026-10-01",
  modules: ["@nuxt/ui", "@nuxt/fonts", "@nuxt/eslint", "@nuxtjs/i18n"],
  // ESLint (eslint.config.mjs) thus knows the auto-imports and the layers; no formatting rule.
  eslint: { config: { stylistic: false } },
  // The text of the console is in the catalogues of the layers (i18n/locales/{fr,en}.json, one per layer, each key under its layer's
  // prefix): French is the reference. No language in the URLs; the plugin of the shell picks the language (ADR 0080), the module detects none.
  i18n: {
    strategy: "no_prefix",
    detectBrowserLanguage: false,
    defaultLocale: "fr",
    locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }],
    experimental: { typedOptionsAndMessages: "default" },
  },
  css: ["~/assets/css/main.css"],
  // Dark for whoever has chosen nothing (color-mode remembers a choice, « Auto » included, in localStorage, and keeps it).
  colorMode: { preference: "dark", fallback: "dark", classSuffix: "" },
  routeRules: { "/api/**": { proxy: `${core}/**` } },
  // Où le build est écrit : .output par défaut ; à côté (.output-next) quand une mise à jour construit la prochaine console pendant que
  // celle-ci sert, puis la met à sa place (core/cli/debussy_cli/stack.py, next_console_steps et switch_console).
  nitro: { output: { dir: process.env.CONSOLE_OUTPUT_DIR || ".output" } },
  icon: {
    // Not under /api: all of /api/** is relayed to the gateway, which serves no icons.
    localApiEndpoint: "/_nuxt_icon",
    // The icons of the shell and the bricks go into the bundle, including those named in a .ts (a brick's navigation entry).
    clientBundle: { scan: { globInclude: ["app/**/*.{vue,ts}"] } },
  },
  // The styles name their fonts in --sk-font-* tokens, never in a font-family the module would find: each family is declared globally.
  fonts: {
    families: [
      { name: "Schibsted Grotesk", provider: "google", global: true, weights: [400, 500, 600, 700] },
      { name: "JetBrains Mono", provider: "google", global: true, weights: [400, 500, 600] },
      { name: "Newsreader", provider: "google", global: true, weights: [400, 500, 600], styles: ["normal", "italic"] },
      { name: "Space Grotesk", provider: "google", global: true, weights: [400, 500, 600, 700] },
      { name: "Unbounded", provider: "google", global: true, weights: [400, 500, 600] },
      { name: "Big Shoulders", provider: "google", global: true, weights: [600, 700, 800] },
      { name: "Archivo", provider: "google", global: true, weights: [400, 500, 600, 700, 800] },
      { name: "Rubik", provider: "google", global: true, weights: [400, 500, 600, 700] },
    ],
  },
  // The tab's title and its favicon are the instance's: the layout sets them (its titleTemplate, the favicon under the same key).
  app: { head: { link: [{ key: "icon", rel: "icon", type: "image/svg+xml", href: "/debussy.svg" }] } },
  devtools: { enabled: false },
});
