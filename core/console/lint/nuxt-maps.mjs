// What Nuxt knows of the console's names, read from the maps `nuxt prepare` writes in .nuxt/: which file exports each auto-imported util and
// composable, which file holds each component, and so whose layer each name is. Shared by test/vue-hooks.mjs (which compiles a .vue the way
// Nuxt would) and by the rules of lint/debussy.mjs (`layer-calls` reads the owner of a name here instead of guessing it from a prefix).
// Interface: `generated`, `importLines`, `componentLines`, `owners`, `layerOf`, `declaredInterface`, `shellInterface`. Each map takes the .nuxt/ it
// reads (the console's own by default): an extension's repository lints with its own, where the console is the one installed, `…/debussy_cli/console/`.
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const NUXT = resolve(ROOT, ".nuxt");

/** A generated map's text. */
export function generated(file, nuxt = NUXT) {
  try { return readFileSync(resolve(nuxt, file), "utf8"); }
  catch { throw new Error(`.nuxt/${file} is missing: run pnpm install (nuxt prepare writes it)`); }
}

/** The utils and composables Nuxt auto-imports: `[names, src]`, `src` relative to .nuxt/ without its extension. */
export const importLines = (nuxt) => [...generated("imports.d.ts", nuxt).matchAll(/^export \{ (.+) \} from '(.+)';$/gm)].map(([, names, src]) => [names.split(", "), src]);

/** The components of the console (Nuxt UI's and the lazy twins excluded): `[name, path]`, `path` relative to .nuxt/. */
export const componentLines = (nuxt) =>
  [...generated("components.d.ts", nuxt).matchAll(/^export const (\w+): typeof import\("(\.\.\/(?:[^"]*\/debussy_cli\/console\/)?(?:app|layers)\/[^"]+\.vue)"\)\['default'\]$/gm)].map(([, name, path]) => [name, path]);

/** Whose a path (relative to .nuxt/) is: a layer's name, `shell` for app/, null for anything else. */
export function layerOf(src) {
  const m = /^\.\.\/(?:.*\/debussy_cli\/console\/)?(?:layers\/(\w+)|(app))\//.exec(src);
  return m ? (m[1] ?? "shell") : null;
}

const memo = new Map();
/** Each auto-imported name and its owner's layer (`shell` or a layer; names that are no layer's are left out): `{ values, components }`. */
export function owners(nuxt = NUXT) {
  if (memo.has(nuxt)) return memo.get(nuxt);
  const values = new Map();
  for (const [names, src] of importLines(nuxt)) {
    const layer = layerOf(src);
    if (layer) for (const name of names) values.set(name, layer);
  }
  const components = new Map(componentLines(nuxt).map(([name, path]) => [name, layerOf(path)]));
  memo.set(nuxt, { values, components });
  return memo.get(nuxt);
}

/** The names a layer offers the others: `layers/<layer>/interface.json`, a sorted list. */
export function declaredInterface(layer, root = ROOT) {
  try { return JSON.parse(readFileSync(resolve(root, "layers", layer, "interface.json"), "utf8")); } catch { return []; }
}

/** The part of the shell offered to the extensions' console layers: `app/interface.json`, a sorted list (utils, composables, components, and the app.config keys a layer fills). */
export const shellInterface = (root = ROOT) => JSON.parse(readFileSync(resolve(root, "app", "interface.json"), "utf8"));
