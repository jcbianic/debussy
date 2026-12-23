// The console's own icons (Lucide's and Debussy's) drawn by the stylesheet: every name the sources say (`i-lucide-x`), in one file of the build. `<UIcon>` is then a bare
// `<span>` (utils/icon.ts): no component an icon, no `<style>` in each page's head, no runtime that reads the whole stylesheet to know what it holds. A name said by no source
// (an instance's own choice) is still Nuxt UI's, which fetches it.
import { existsSync, globSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { basename, join } from "node:path";
import { addTemplate, addVitePlugin, defineNuxtModule } from "nuxt/kit";
import { iconSheet, iconsSaid } from "./sheet.mjs";

export default defineNuxtModule({
  meta: { name: "debussy-icons" },
  setup(_options, nuxt) {
    const lucide = JSON.parse(readFileSync(createRequire(import.meta.url).resolve("@iconify-json/lucide/icons.json"), "utf8")) as { icons: Record<string, { body: string }>; aliases?: Record<string, { parent: string }> };
    const own = join(nuxt.options.rootDir, "app/assets/icons");
    const icons = () => {
      const said = iconsSaid(Object.values((nuxt.options.appConfig as { ui?: { icons?: Record<string, string> } }).ui?.icons ?? {}).join(" "));   // those Nuxt UI draws of itself
      for (const layer of nuxt.options._layers) for (const file of globSync("**/*.{vue,ts}", { cwd: layer.config.srcDir, exclude: (f) => f === "node_modules" }).sort()) iconsSaid(readFileSync(join(layer.config.srcDir, file), "utf8"), said);
      const debussy = Object.fromEntries((existsSync(own) ? globSync("*.svg", { cwd: own }) : []).map((f) => [basename(f, ".svg"), readFileSync(join(own, f), "utf8").replace(/^[\s\S]*?<svg([^>]*)>/, (_, a: string) => `<g${a.replace(/\s(xmlns|viewBox)="[^"]*"/g, "")}>`).replace(/<\/svg>\s*$/, "</g>")]));
      return [...said].flatMap((name) => {   // as the sources say them, file by file: `iconSheet` keeps together those a page draws together
        const [set, icon] = [name.slice(0, name.indexOf(":")), name.slice(name.indexOf(":") + 1)];
        const body = set === "debussy" ? debussy[icon] : lucide.icons[icon]?.body ?? lucide.icons[lucide.aliases?.[icon]?.parent ?? ""]?.body;
        return body ? [{ name, body }] : [];
      });
    };
    nuxt.options.css.push(addTemplate({ filename: "icons.css", write: true, getContents: () => iconSheet(icons()) }).dst);
    addTemplate({ filename: "icons.mjs", write: true, getContents: () => `export default new Set(${JSON.stringify(icons().map((i) => i.name).join(" "))}.split(" "));` });
    nuxt.hook("prepare:types", ({ declarations }) => { declarations.push('declare module "#build/icons.mjs" { const icons: ReadonlySet<string>; export default icons }'); });
    // Nuxt UI's own components draw theirs by its `Icon.vue`: the console's instead.
    addVitePlugin({
      name: "debussy-icons",
      enforce: "pre",
      resolveId: (id: string, from?: string) => (/(^|\/)Icon\.vue$/.test(id) && from?.includes("/@nuxt/ui/") ? join(nuxt.options.rootDir, "app/components/UIcon.ts") : undefined),
    });
  },
});
