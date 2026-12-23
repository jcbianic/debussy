// Makes `pnpm typecheck` light. The types Nuxt writes give every template all the auto-imports and all the components with their lazy twins: some 3300 names, which TypeScript copies for each
// component it checks. Here they keep those that a template says, until the check is over: the editor finds them whole. One that this module would have missed is an error where it is used:
// TypeScript says so of an auto-import, and `checkUnknownComponents` of a component, which would else take any prop.
import { globSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { defineNuxtModule } from "nuxt/kit";
import { GIVEN, onlySaid, said } from "../lint/names.mjs";

export default defineNuxtModule({
  meta: { name: "debussy-typecheck" },
  setup(_options, nuxt) {
    if (!process.argv.includes("typecheck")) return;
    const whole = new Map<string, string>();
    nuxt.hook("app:templates", (app) => {
      const files = new Set(nuxt.options._layers.flatMap(({ config: { rootDir } }) => globSync("**/*.vue", { cwd: rootDir, exclude: (path) => /(^|\/)node_modules$/.test(path) }).map((file) => resolve(rootDir, file))));
      const names = said([...files].flatMap((file) => /<template[^]*<\/template>/.exec(readFileSync(file, "utf8")) ?? []));
      app.templates = app.templates.map((template) => (template.filename! in GIVEN
        ? { ...template, getContents: async (data) => {
            whole.set(template.filename!, await template.getContents!(data));
            return onlySaid(template.filename, whole.get(template.filename!), names);
          } }
        : template));
    });
    process.on("exit", () => { for (const [file, text] of whole) writeFileSync(resolve(nuxt.options.buildDir, file), text); });
    for (const signal of ["SIGINT", "SIGTERM"]) process.once(signal, () => process.exit(1));   // a signal left to itself ends the check without its `exit`
    nuxt.hook("prepare:types", ({ tsConfig }) => { tsConfig.vueCompilerOptions = { ...tsConfig.vueCompilerOptions, checkUnknownComponents: true }; });
  },
});
