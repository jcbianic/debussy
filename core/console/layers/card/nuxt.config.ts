// Its pages are the orchestrators, its components (components/card/) presenters, its composables the deep modules that speak to the gateway, utils/cards.ts its pure model. It carries no CSS: the look lives in the shell's app/assets/css/.
export default defineNuxtConfig({
  // Messages: i18n/locales/{fr,en}.json, every key under `card.` (ADR 0082); the shell's module merges them with the others'.
  i18n: { locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }] },
});
