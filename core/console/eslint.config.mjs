// ESLint de la console : les règles recommandées de Nuxt (Vue, TypeScript), sans mise en forme, et les règles d'architecture du
// projet (lint/debussy.mjs). `pnpm lint` ; la preuve que chaque règle mord est dans lint/rules.test.mjs.
import withNuxt from "./.nuxt/eslint.config.mjs";
import { BRICKS, UTILITY_CLASSES, pageSyntax, plugin, presenterSyntax, shellSyntax } from "./lint/debussy.mjs";

export default withNuxt(
  {
    name: "debussy/look",
    files: ["**/*.vue"],
    plugins: { debussy: plugin },
    rules: {
      "vue/no-restricted-block": ["error", { element: "style", message: "le CSS vit dans app/assets/css/ (theme/ et components/), jamais dans un .vue" }],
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
    name: "debussy/pages-in-the-frame",
    files: BRICKS.map((b) => `layers/${b}/app/pages/**/*.vue`),
    rules: { "vue/no-restricted-syntax": ["error", ...pageSyntax] },
  },
  {
    name: "debussy/no-layout-rules",
    // Mise en forme : le style dense des gabarits reste (pas de règle stylistique, cf. nuxt.config.ts `eslint.config.stylistic`).
    rules: { "vue/first-attribute-linebreak": "off" },
  },
);
