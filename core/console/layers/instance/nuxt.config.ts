// The instance in the console: a Nuxt layer, like a brick, without being one (ADR 0015). Its page is the orchestrator, its
// components (components/instance/) presenters, its composables the gateway's relay (/instance), utils/instance.ts its pure model.
// No CSS here: the look lives in the shell's app/assets/css/.
export default defineNuxtConfig({
  // Its messages: i18n/locales/{fr,en}.json, every key under `instance.` (ADR 0082). The shell's module merges them with the others'.
  i18n: { locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }] },
});
