// The file that draws the Latin letters of each family the console declares (nuxt.config.ts, `fonts`), from the sheet @nuxt/fonts makes of them. The server names in a page's head
// those its style draws with (`fontLinks`, app/utils/appearance.ts). `nuxt prepare` makes no such sheet: there are none then.
import { addTemplate, defineNuxtModule } from "nuxt/kit";
import { latinFiles } from "./latin.mjs";

export default defineNuxtModule({
  meta: { name: "debussy-fonts" },
  setup(_options, nuxt) {
    addTemplate({
      filename: "latin-fonts.mjs",
      write: true,
      async getContents(data) {
        const sheet = data.app.templates.find((t) => t.filename === "nuxt-fonts-global.css");
        return `export default ${JSON.stringify(latinFiles((await sheet?.getContents?.({ ...data, options: {} })) ?? ""))};`;
      },
    });
    nuxt.hook("prepare:types", ({ declarations }) => { declarations.push('declare module "#build/latin-fonts.mjs" { const files: Readonly<Record<string, string>>; export default files }'); });
  },
});
