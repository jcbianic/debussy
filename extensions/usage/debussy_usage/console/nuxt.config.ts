// The console layer of the `usage` extension (ADR 0057 D10, ADR 0085): a plugin, its pure helpers, its page `/usage`, its CSS and its
// messages (`i18n/locales/{fr,en}.json`, every key under `usage.`).
import { fileURLToPath } from "node:url";

export default defineNuxtConfig({
  css: [fileURLToPath(new URL("./assets/usage.css", import.meta.url))],
  i18n: { locales: [{ code: "fr", language: "fr", name: "Français", file: "fr.json" }, { code: "en", language: "en", name: "English", file: "en.json" }] },
});
