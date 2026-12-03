// What Nuxt knows of the console's names, read from the maps `nuxt prepare` writes in .nuxt/: which file exports each auto-imported util and
// composable, which file holds each component, and so whose layer each name is. Shared by test/vue-hooks.mjs (which compiles a .vue the way
// Nuxt would) and by the rules of lint/debussy.mjs (`layer-calls` reads the owner of a name here instead of guessing it from a prefix).
// Interface: `generated`, `importLines`, `componentLines`, `owners`, `layerOf`, `declaredInterface`.
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const NUXT = resolve(ROOT, ".nuxt");

/** A generated map's text. */
export function generated(file) {
  try { return readFileSync(resolve(NUXT, file), "utf8"); }
  catch { throw new Error(`.nuxt/${file} is missing: run pnpm install (nuxt prepare writes it)`); }
}

/** The utils and composables Nuxt auto-imports: `[names, src]`, `src` relative to .nuxt/ without its extension. */
export const importLines = () => [...generated("imports.d.ts").matchAll(/^export \{ (.+) \} from '(.+)';$/gm)].map(([, names, src]) => [names.split(", "), src]);

/** The components of the console (Nuxt UI's and the lazy twins excluded): `[name, path]`, `path` relative to .nuxt/. */
export const componentLines = () =>
  [...generated("components.d.ts").matchAll(/^export const (\w+): typeof import\("(\.\.\/(?:app|layers)\/[^"]+\.vue)"\)\['default'\]$/gm)].map(([, name, path]) => [name, path]);

/** Whose a path (relative to .nuxt/) is: a layer's name, `shell` for app/, null for anything else. */
export function layerOf(src) {
  const m = /^\.\.\/(?:layers\/(\w+)|(app))\//.exec(src);
  return m ? (m[1] ?? "shell") : null;
}

let memo;
/** Each auto-imported name and its owner's layer (`shell` or a layer; names that are no layer's are left out): `{ values, components }`. */
export function owners() {
  if (memo) return memo;
  const values = new Map();
  for (const [names, src] of importLines()) {
    const layer = layerOf(src);
    if (layer) for (const name of names) values.set(name, layer);
  }
  const components = new Map(componentLines().map(([name, path]) => [name, layerOf(path)]));
  return (memo = { values, components });
}

/** The names a layer offers the others: `layers/<layer>/interface.json`, a sorted list. */
export function declaredInterface(layer, root = ROOT) {
  try { return JSON.parse(readFileSync(resolve(root, "layers", layer, "interface.json"), "utf8")); } catch { return []; }
}
