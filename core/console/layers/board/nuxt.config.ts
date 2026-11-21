// The console's Board brick: a Nuxt layer (registered on its own, like every folder of layers/). Its pages are the orchestrators (a
// board's cards, /boards/<id>, which its sidebar entry opens; the list of boards and each one's configuration, pages of the instance:
// /instance/boards, /instance/boards/<id>), its
// components (components/board/) presenters, its composables the deep modules that speak to the gateway, utils/boards.ts its pure model.
// It carries no CSS: the look lives in the shell's app/assets/css/. A board's cards, it reads and moves them through the gateway
// (/cards?board=, /cards/{id}/state), importing nothing from the Card layer: the card's board admits or refuses a move, in the domain.
export default defineNuxtConfig({
  // Its messages: i18n/locales/{fr,en}.json, every key under `board.` (ADR 0082). The shell's module merges them with the others'.
  i18n: { locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }] },
});
