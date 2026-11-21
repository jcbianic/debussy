// The ESLint of the extensions' console layers (`extensions/<x>/debussy_<x>/console`), which live outside this folder: run from `extensions/`
// with this file (`pnpm lint` does, and lint/rules.test.mjs). Only the i18n rules apply to them: Nuxt's configuration is kept for its parsers
// and plugins, its rules dropped. Widening it to the rest of the console's rules is another subject.
import vueI18n from "@intlify/eslint-plugin-vue-i18n";
import withNuxt from "./.nuxt/eslint.config.mjs";
import { RAW_TEXT } from "./lint/debussy.mjs";

const parsersOnly = (await withNuxt(...vueI18n.configs["flat/base"])).map((config) => Object.fromEntries(Object.entries(config).filter(([key]) => key !== "rules")));

export default [
  ...parsersOnly,
  { name: "debussy/extensions-i18n", files: ["*/debussy_*/console/**/*.vue"], rules: { "@intlify/vue-i18n/no-raw-text": ["error", RAW_TEXT], "@intlify/vue-i18n/no-dynamic-keys": "error" } },
  { name: "debussy/extensions-i18n-ts", files: ["*/debussy_*/console/**/*.ts"], rules: { "@intlify/vue-i18n/no-dynamic-keys": "error" } },
];
