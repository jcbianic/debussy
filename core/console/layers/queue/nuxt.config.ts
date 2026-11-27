// The Queue brick in the console: a Nuxt layer (registered on its own, like every folder of layers/). Its page is the orchestrator
// (a tab of Observabilité, pages/observability/queue.vue), its components (components/queue/) presenters, its composables the gateway's relay (/queue), utils/queue.ts its
// pure model. No CSS here: the look lives in the shell's app/assets/css/.
export default defineNuxtConfig({
  // Its messages: i18n/locales/{fr,en}.json, every key under `queue.` (ADR 0082). The shell's module merges them with the others'.
  i18n: { locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }] },
});
