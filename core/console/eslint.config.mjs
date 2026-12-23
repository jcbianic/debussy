// Nuxt's recommended rules (Vue, TypeScript) without formatting, and the project's architecture rules (lint/debussy.mjs). lint/rules.test.mjs proves
// that each rule bites.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import vueI18n from "@intlify/eslint-plugin-vue-i18n";
import withNuxt from "./.nuxt/eslint.config.mjs";
import { BRICKS, COMPOSER_HOME, DIRECTOR_HOME, RAW_TEXT, READ_HOME, TOAST_HOME, SESSION_PATH_HOME, TIME_ZONE_HOME, UTILITY_CLASSES, keymapSyntax, pageSyntax, plugin, presenterSyntax, regionSyntax, shellSyntax } from "./lint/debussy.mjs";
import { declaredInterface } from "./lint/nuxt-maps.mjs";

const CATALOGUES = ["i18n/locales/*.json", "layers/*/i18n/locales/*.json", "e2e/probe/*/console/i18n/locales/*.json"];

export default withNuxt(
  ...vueI18n.configs["flat/base"],
  {
    name: "debussy/i18n-no-raw-text",
    files: ["**/*.vue"],
    rules: { "@intlify/vue-i18n/no-raw-text": ["error", RAW_TEXT] },
  },
  {
    name: "debussy/i18n-keys",
    files: ["**/*.{ts,vue}"],
    ignores: ["app/composables/useLabel.ts"],   // the one place a key is dynamic: it translates the key a `tk(…)` carries
    rules: { "@intlify/vue-i18n/no-dynamic-keys": "error" },
  },
  {
    name: "debussy/i18n-catalogues",
    files: CATALOGUES,
    settings: { "vue-i18n": { localeDir: CATALOGUES.map((pattern) => ({ pattern, localeKey: "file" })), messageSyntaxVersion: "^11.0.0" } },
    rules: { "@intlify/vue-i18n/valid-message-syntax": "error" },
  },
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
    // What an extension's console layer takes of the console: its offered part only (ADR 0104 D1). The probe is the layer the core lints so; an
    // extension's repository loads the same rule from the Debussy it declares.
    name: "debussy/layer-calls-extension",
    files: ["e2e/probe/*/console/**/*.{ts,vue}"],
    plugins: { debussy: plugin },
    rules: { "debussy/layer-calls": ["error", { extension: true }] },
  },
  {
    name: "debussy/plain-export",
    files: ["app/**/*.ts", "layers/**/*.ts"],
    ignores: ["**/*.test.ts"],
    plugins: { debussy: plugin },
    rules: { "debussy/plain-export": "error" },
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
    name: "debussy/director-predicate",
    files: ["app/**/*.{ts,vue}", "layers/**/*.{ts,vue}"],
    ignores: [DIRECTOR_HOME],
    plugins: { debussy: plugin },
    rules: { "debussy/director-predicate": "error" },
  },
  {
    name: "debussy/one-read",
    files: ["app/**/*.{ts,vue}", "layers/**/*.{ts,vue}"],
    ignores: [READ_HOME, "**/*.test.ts"],
    plugins: { debussy: plugin },
    rules: { "debussy/one-read": "error" },
  },
  {
    name: "debussy/one-toast",
    files: ["app/**/*.{ts,vue}", "layers/**/*.{ts,vue}"],
    ignores: [TOAST_HOME, "**/*.test.ts"],
    plugins: { debussy: plugin },
    rules: { "debussy/one-toast": "error" },
  },
  {
    name: "debussy/u-named-whole",
    files: ["**/*.{ts,vue}"],
    plugins: { debussy: plugin },
    rules: { "debussy/u-named-whole": "error" },
  },
  {
    name: "debussy/one-composer",
    files: ["**/*.vue"],
    ignores: [COMPOSER_HOME],
    plugins: { debussy: plugin },
    rules: { "debussy/one-composer": "error" },
  },
  {
    name: "debussy/narrow-interface",
    files: ["app/components/**/*.vue", ...BRICKS.map((b) => `layers/${b}/app/components/**/*.vue`)],
    plugins: { debussy: plugin },
    rules: { "debussy/narrow-interface": "error" },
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
    ignores: ["**/*Region.vue"],
    rules: { "no-restricted-syntax": ["error", ...presenterSyntax], "vue/no-restricted-syntax": ["error", ...presenterSyntax] },
  },
  {
    name: "debussy/regions-act-through-their-layer",
    files: ["app/components/**/*Region.vue", ...BRICKS.map((b) => `layers/${b}/app/components/**/*Region.vue`)],
    rules: { "no-restricted-syntax": ["error", ...regionSyntax], "vue/no-restricted-syntax": ["error", ...regionSyntax] },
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
    // `pnpm lint` keeps each file's result in a cache (node_modules/.cache/eslint/), which ESLint drops when the config changes, never when
    // a rule's code does: the rules' fingerprint is in the config, so a rule edited in lint/debussy.mjs lints every file again; so does a layer's
    // interface.json, which `layer-calls` reads (a name taken out of one is a file to lint again).
    name: "debussy/cache",
    settings: { debussyRules: createHash("sha256").update(readFileSync(new URL("./lint/debussy.mjs", import.meta.url)))
      .update(readFileSync(new URL("./lint/nuxt-maps.mjs", import.meta.url)))
      .update(JSON.stringify(BRICKS.map((b) => declaredInterface(b)))).digest("hex") },
  },
  {
    name: "debussy/no-layout-rules",
    // Formatting: the templates' dense style stays (no stylistic rule, cf. nuxt.config.ts `eslint.config.stylistic`).
    rules: { "vue/first-attribute-linebreak": "off" },
  },
);
