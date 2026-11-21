// The Account brick in the console: a Nuxt layer. Its pages are the orchestrators (the Compte page; the tab Quota of the Observabilité
// page), its components (components/account/) presenters, its composables the gateway's relay (/account), utils/account.ts its pure
// model. No CSS here: the look lives in the shell's app/assets/css/.
export default defineNuxtConfig({
  // Its messages: i18n/locales/{fr,en}.json, every key under `account.` (ADR 0080). The shell's module merges them with the others'.
  i18n: { locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }] },
});
