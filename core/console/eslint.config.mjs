// The console's ESLint: Nuxt's recommended rules (Vue, TypeScript), without formatting, and the project's architecture rules
// (lint/debussy.mjs). `pnpm lint`; the proof that each rule bites is in lint/rules.test.mjs.
import withNuxt from "./.nuxt/eslint.config.mjs";
import { BRICKS, SESSION_PATH_HOME, TIME_ZONE_HOME, UTILITY_CLASSES, keymapSyntax, pageSyntax, plugin, presenterSyntax, shellSyntax } from "./lint/debussy.mjs";

export default withNuxt(
  {
    name: "debussy/look",
    files: ["**/*.vue"],
    plugins: { debussy: plugin },
    rules: {
      "vue/no-restricted-block": ["error", { element: "style", message: "CSS lives in app/assets/css/ (theme/ and components/), never in a .vue" }],
      "vue/no-restricted-class": ["error", ...UTILITY_CLASSES],
    },
  },
  {
    name: "debussy/layers",
    files: ["app/**/*.{ts,vue}", "layers/**/*.{ts,vue}"],
    plugins: { debussy: plugin },
    rules: { "debussy/layer-boundary": "error" },
  },
  {
    name: "debussy/layer-calls",
    files: ["layers/**/*.{ts,vue}"],
    plugins: { debussy: plugin },
    rules: { "debussy/layer-calls": "error" },
  },
  {
    name: "debussy/session-link",
    files: ["app/**/*.{ts,vue}", "layers/**/*.{ts,vue}"],
    ignores: [SESSION_PATH_HOME, "layers/session/nuxt.config.ts", "**/*.test.ts"],
    plugins: { debussy: plugin },
    rules: { "debussy/session-link": "error" },
  },
  {
    name: "debussy/time-zone",
    files: ["app/**/*.{ts,vue}", "layers/**/*.{ts,vue}"],
    ignores: [TIME_ZONE_HOME],
    plugins: { debussy: plugin },
    rules: { "debussy/time-zone": "error" },
  },
  {
    name: "debussy/shell-names-no-brick",
    files: ["app/**/*.{ts,vue}"],
    ignores: ["app/layouts/default.vue"],
    rules: { "no-restricted-syntax": ["error", ...shellSyntax], "vue/no-restricted-syntax": ["error", ...shellSyntax] },
  },
  {
    name: "debussy/components-present",
    files: ["app/components/**/*.vue", ...BRICKS.map((b) => `layers/${b}/app/components/**/*.vue`)],
    rules: { "no-restricted-syntax": ["error", ...presenterSyntax], "vue/no-restricted-syntax": ["error", ...presenterSyntax] },
  },
  {
    // A layer's components bind no key either: presenterSyntax holds it there.
    name: "debussy/one-keymap",
    files: BRICKS.flatMap((b) => [`layers/${b}/app/pages/**/*.vue`, `layers/${b}/app/composables/**/*.ts`]),
    rules: { "no-restricted-syntax": ["error", ...keymapSyntax] },
  },
  {
    name: "debussy/pages-in-the-frame",
    files: BRICKS.map((b) => `layers/${b}/app/pages/**/*.vue`),
    rules: { "vue/no-restricted-syntax": ["error", ...pageSyntax] },
  },
  {
    name: "debussy/no-layout-rules",
    // Formatting: the templates' dense style stays (no stylistic rule, cf. nuxt.config.ts `eslint.config.stylistic`).
    rules: { "vue/first-attribute-linebreak": "off" },
  },
);
