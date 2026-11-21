// A console layer of an extension: its CSS is declared here, by the layer, never in the console's own app/assets/css (ADR 0057, D11).
import { fileURLToPath } from "node:url";

export default defineNuxtConfig({
  css: [fileURLToPath(new URL("./assets/probe.css", import.meta.url))],
  // Its messages: i18n/locales/{fr,en}.json, every key under `probe.`: an extension brings its own language, the core names nothing (ADR 0057, 0073).
  i18n: { locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }] },
});
