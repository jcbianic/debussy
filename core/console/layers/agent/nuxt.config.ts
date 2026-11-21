// The Agent brick in the console: a Nuxt layer. Its page is the orchestrator (the tab Agents of the Observabilité page), its components
// (components/agent/) presenters, its composables the gateway's relay (/assignments), utils/assignments.ts its shapes. No CSS here: the look lives
// in the shell's app/assets/css/.
export default defineNuxtConfig({
  // Its messages: i18n/locales/{fr,en}.json, every key under `agent.` (ADR 0082). The shell's module merges them with the others'.
  i18n: { locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }] },
});
