// The console only relays the gateway (/api/** by server/api/[...path].ts, whose address is read when the console runs: `NUXT_CORE_URL`), with no
// business rule. app/ is the shell; each brick is a Nuxt layer in layers/<brick>/. A layer's page declares itself in its meta (`observability`: a tab
// of that page; `library`: a kind of the Library), which the shell reads from the router.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { delimiter, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { headScript } from "./app/utils/appearance";
import { coldCurtain } from "./app/utils/curtain";
import { earlyScript } from "./app/utils/early";

// Cold start: a console that has just started, or whose gateway does not answer, leaves `/` to the browser (server/utils/warm.ts), behind the curtain that
// the first byte carries. Nuxt takes this template out when the app has drawn the page (`spaLoadingTemplateLocation: "body"`). It has no Vue and no useHead: a script
// sets <html data-palette data-style> from the cookies, with the defaults of utils/appearance.ts, as color-mode does for the mode. `build:before` writes it into the build folder.
const here = (path: string) => fileURLToPath(new URL(path, import.meta.url));
const curtainTemplate = here(".nuxt/curtain-template.html");
function writeCurtainTemplate() {
  const scene = readFileSync(here("app/assets/brand/clair-de-lune.svg.txt"), "utf8");
  const script = `<script>${headScript()}</script>`;
  mkdirSync(dirname(curtainTemplate), { recursive: true });
  // Both languages, from the catalogues: the template is drawn before any catalogue, in the language the browser kept (French when it kept none).
  const words = (lang: "fr" | "en") => { const c = JSON.parse(readFileSync(here(`i18n/locales/${lang}.json`), "utf8")).shell.curtain; return { status: c.starting, slow: c.slow, by: c.poweredBy }; };
  writeFileSync(curtainTemplate, script + coldCurtain(scene, { fr: words("fr"), en: words("en") }));
}

export default defineNuxtConfig({
  // The console layers of the extensions the instance turns on: `debussy start` computes them (core/cli/debussy_cli/stack.py) and hands
  // them over by the environment, never named here (ADR 0057, D10). None: the console is the one of Debussy alone.
  extends: (process.env.DEBUSSY_CONSOLE_LAYERS ?? "").split(delimiter).filter(Boolean),
  // The gateway's types are imported by name, never by Nuxt: what it writes in .nuxt/ is thus the same before `pnpm gen:gateway` made them (a fresh clone) and after.
  ignore: ["app/utils/gateway.gen.ts"],
  compatibilityDate: "2026-10-01",
  // No telemetry, so no consent prompt: a build (`debussy update`, `debussy start`) has no terminal, and Nuxt's prompt crashes it.
  telemetry: false,
  modules: ["@nuxt/ui", "@nuxt/fonts", "@nuxt/eslint", "@nuxtjs/i18n"],
  // ESLint (eslint.config.mjs) thus knows the auto-imports and the layers; no formatting rule.
  eslint: { config: { stylistic: false } },
  // The text of the console is in the catalogues of the layers (i18n/locales/{fr,en}.json, one per layer, each key under its layer's
  // prefix): French is the reference. No language in the URLs; the plugin of the shell picks the language (ADR 0082), the module detects none.
  i18n: {
    strategy: "no_prefix",
    detectBrowserLanguage: false,
    defaultLocale: "fr",
    locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }],
    // A catalogue's address carries the hash of every layer's catalogues: a browser keeps it a year instead of asking it again every 10 s.
    experimental: { typedOptionsAndMessages: "default", httpCacheDuration: 31536000 },
  },
  css: ["~/assets/css/tailwind.css", "~/assets/css/main.css"],
  // `<NuxtLink>` is the console's own (app/components/NuxtLink.ts): Nuxt's has a priority of 10, and a folder of components the number of its layers.
  components: [{ path: "~/components", priority: 100 }],
  // A page's scripts come in a few files, never one for each set of modules two pages share (a hundred files a page, asked six at a time on a network, each linked by hand at
  // a navigation): what the app starts with, the shell (the layout and all it draws, on every page), and what pages share, by the pages that share it.
  vite: { $client: { build: { rolldownOptions: { output: { codeSplitting: { groups: [
    { name: "core", tags: ["$initial"], priority: 3 },
    { name: "shell", test: /[\\/]app[\\/]layouts[\\/]default\.vue/, priority: 2 },
    { name: "shared", minShareCount: 2, entriesAware: true, entriesAwareMergeThreshold: 10_000, priority: 1 },
  ] } } } } } },
  // Dark for whoever has chosen nothing (color-mode remembers a choice, « Auto » included, in localStorage, and keeps it).
  colorMode: { preference: "dark", fallback: "dark", classSuffix: "" },
  // /api/** is relayed by server/api/[...path].ts (after the Host and Origin check), not by a route rule: those run before the middleware.
  runtimeConfig: { coreUrl: "http://127.0.0.1:3151" },   // NUXT_CORE_URL sets it when the console runs: a build serves any gateway
  spaLoadingTemplate: curtainTemplate,
  // A page is asked for when the reader comes to its link (plugins/ahead.client.ts: its code when he reaches it, what it reads once he rests on it; the option is for the links
  // Nuxt UI draws), not as soon as the link is seen (the sidebar links to every page, so each load would fetch and evaluate them all), and the first bytes carry no
  // `<link rel=prefetch>` of the chunks a page might import one day.
  experimental: { spaLoadingTemplateLocation: "body", defaults: { nuxtLink: { prefetchOn: { visibility: false, interaction: true } } } },
  hooks: {
    "build:before": writeCurtainTemplate,
    "build:manifest": (manifest) => { for (const chunk of Object.values(manifest)) chunk.prefetch = false; },
  },
  // Where the build is written: .output by default; .output-next when an update builds the next console while this one serves, then puts it in its
  // place (core/cli/debussy_cli/stack.py, next_console_steps and switch_console).
  // The assets are compressed once, at the build (brotli at its best, and gzip), and served so to a browser that accepts it: entry.css
  // weighs 818 KB raw, 105 KB in brotli. Nothing is compressed per answer here, so serving one costs what serving the raw file did.
  nitro: { output: { dir: process.env.CONSOLE_OUTPUT_DIR || ".output" }, compressPublicAssets: { gzip: true, brotli: true } },
  // No source map of the server: nothing reads one (Debussy runs it without `--enable-source-maps`), and writing them takes the build from 3 GB to 4 at its peak,
  // over what the queue lets a job weigh on a machine of 16.
  $production: { sourcemap: { server: false } },
  // Tailwind emits the theme of the Nuxt UI components the sources name (`UButton`, `<UPopover>`, every layer's, the extensions' too) and
  // of those they draw, not of all 125: 177 KB of utilities become 60, and every restyle matches fewer rules. A component is thus named
  // whole in the sources, never composed (`U${kind}`): ESLint's `debussy/u-named-whole`.
  ui: { experimental: { componentDetection: true } },
  icon: {
    // The icons the sources name are drawn by the build's stylesheet (modules/icons): what is here serves the others, the names an instance chooses, one by one.
    // Not under /api: all of /api/** is relayed to the gateway, which serves no icons.
    localApiEndpoint: "/_nuxt_icon",
    // Debussy's own icons (`i-debussy-<name>`), drawn as Lucide's are (a stroke of 2, `currentColor`): the sources of a link a brand
    // would otherwise draw (Notion, Claude).
    customCollections: [{ prefix: "debussy", dir: "./app/assets/icons" }],
  },
  // The styles name their fonts in --sk-font-* tokens, never in a font-family the module would find: each family is declared globally.
  // Only the subsets French and English write (latin, and latin-ext for the names they quote): no face for Cyrillic, Greek or Vietnamese,
  // which the console never writes; a text in those scripts is drawn in the system's face. Never the reader's own copy of a family (`local()`):
  // a page names in its head the files it is drawn with (modules/fonts), and the browser asked the system for 14 copies before its first image.
  fonts: {
    defaults: { subsets: ["latin", "latin-ext"] },
    experimental: { disableLocalFallbacks: true },
    families: [
      { name: "Schibsted Grotesk", provider: "google", global: true, weights: [400, 500, 600, 700] },
      { name: "JetBrains Mono", provider: "google", global: true, weights: [400, 500, 600] },
      { name: "Newsreader", provider: "google", global: true, weights: [400, 500, 600], styles: ["normal", "italic"] },
      { name: "Space Grotesk", provider: "google", global: true, weights: [400, 500, 600, 700] },
      { name: "Unbounded", provider: "google", global: true, weights: [400, 500, 600] },
      { name: "Big Shoulders", provider: "google", global: true, weights: [600, 700, 800] },
      { name: "Archivo", provider: "google", global: true, weights: [400, 500, 600, 700, 800] },
      { name: "Rubik", provider: "google", global: true, weights: [400, 500, 600, 700] },
      // The prose a page reads in (`--sk-font-read`): a global token, not a style's to choose, so it is not one of the domain's FONTS.
      { name: "Source Serif 4", provider: "google", global: true, weights: [400, 600], styles: ["normal", "italic"] },
    ],
  },
  // The tab's title and its favicon are the instance's: the layout sets them (its titleTemplate, the favicon under the same key).
  // The door leaves for the console: a layout transition (layouts/door.vue is the door's layout; a transition plays only if the branch that leaves
  // was drawn inside one). Not `out-in`: the scene, fixed, fades over the page already drawn (`.curtain-leave-*`, components/curtain.css).
  // What the reader presses and types before the page is live is kept from the first byte (utils/early.ts).
  app: {
    head: { link: [{ key: "icon", rel: "icon", type: "image/svg+xml", href: "/debussy.svg" }], script: [{ key: "early", innerHTML: earlyScript() }] },
    layoutTransition: { name: "curtain" },
  },
  devtools: { enabled: false },
});
