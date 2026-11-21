// Writes the type of the message keys at `nuxt prepare` (ADR 0082): the keys of the French catalogue of every layer in use, as a global
// `DebussyMessageKey` that the shell's `MessageKey` (app/utils/i18n.ts) reads. The shell does not import the catalogues of the bricks
// (layer-calls, ADR 0057) and needs no running Nuxt: one `nuxt prepare` is enough for `pnpm typecheck` to know a brick's keys.
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { addTypeTemplate, defineNuxtModule } from "nuxt/kit";
import { messageKeyDeclaration } from "../lint/message-keys.mjs";

export default defineNuxtModule({
  meta: { name: "debussy-message-keys" },
  setup(_options, nuxt) {
    const catalogues = () => nuxt.options._layers
      .map((layer) => join(layer.config.rootDir, "i18n/locales/fr.json"))
      .filter(existsSync)
      .map((file) => JSON.parse(readFileSync(file, "utf8")) as Record<string, unknown>);
    addTypeTemplate({ filename: "types/message-keys.d.ts", getContents: () => messageKeyDeclaration(catalogues()), write: true });
  },
});
