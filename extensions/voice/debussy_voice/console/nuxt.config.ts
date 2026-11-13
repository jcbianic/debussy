// The console layer of Voice: its CSS is declared here, by the layer, never in the console's own app/assets/css (ADR 0056, D11).
import { fileURLToPath } from "node:url";

export default defineNuxtConfig({ css: [fileURLToPath(new URL("./assets/voice.css", import.meta.url))] });
