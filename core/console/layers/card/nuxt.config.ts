// The console's Card brick: a Nuxt layer (registered on its own, like every folder of layers/). Its pages are the orchestrators,
// its components (components/card/) presenters, its composables the deep modules that speak to the gateway, utils/cards.ts its
// pure model. It carries no CSS: the look lives in the shell's app/assets/css/.
export default defineNuxtConfig({
  // Its messages: i18n/locales/{fr,en}.json, every key under `card.` (ADR 0080). The shell's module merges them with the others'.
  i18n: { locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }] },
});
