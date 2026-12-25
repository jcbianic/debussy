// The ESLint of the extensions' console layers (`extensions/<x>/debussy_<x>/console`), which live outside this folder: linted with
// `extensions/` as ESLint's `cwd` (by `pnpm lint` and lint/rules.test.mjs). Only the i18n rules apply to them, the one that keeps their Nuxt UI
// components styled (their sources are scanned with the console's) and the one that takes no reader away from where they went (a page of theirs
// leads into the console's): Nuxt's configuration is kept for its parsers and plugins, its rules dropped. Widening it to the rest of the console's
// rules is another subject.
import vueI18n from "@intlify/eslint-plugin-vue-i18n";
import { RAW_TEXT, plugin } from "./lint/debussy.mjs";

// Nuxt's configuration looks for TypeScript from the working folder: its parser is found from this one, wherever ESLint is run from.
const from = process.cwd();
process.chdir(import.meta.dirname);
// Not through `withNuxt`: it also writes the rules' types, .nuxt/eslint-typegen.d.ts, which is the console's ESLint's to write: each would undo the other's at every lint.
const { configs } = await import("./.nuxt/eslint.config.mjs");   // its configuration is made when it is imported
const nuxt = await configs.clone().append(...vueI18n.configs["flat/base"]);
process.chdir(from);
const parsersOnly = nuxt.map((config) => Object.fromEntries(Object.entries(config).filter(([key]) => key !== "rules")));

export default [
  ...parsersOnly,
  { name: "debussy/extensions-i18n", files: ["*/debussy_*/console/**/*.vue"], rules: { "@intlify/vue-i18n/no-raw-text": ["error", RAW_TEXT], "@intlify/vue-i18n/no-dynamic-keys": "error" } },
  { name: "debussy/extensions-i18n-ts", files: ["*/debussy_*/console/**/*.ts"], rules: { "@intlify/vue-i18n/no-dynamic-keys": "error" } },
  { name: "debussy/extensions-u-named-whole", files: ["*/debussy_*/console/**/*.{vue,ts}"], plugins: { debussy: plugin }, rules: { "debussy/u-named-whole": "error" } },
  { name: "debussy/extensions-lead-who-stayed", files: ["*/debussy_*/console/**/*.{vue,ts}"], plugins: { debussy: plugin }, rules: { "debussy/lead-who-stayed": "error" } },
];
