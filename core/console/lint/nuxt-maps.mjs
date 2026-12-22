// What Nuxt knows of the console's names, read from the maps `nuxt prepare` writes in .nuxt/. Shared by test/vue-hooks.mjs and by `layer-calls`
// (lint/debussy.mjs), which reads a name's owner here instead of guessing it from a prefix. Each map takes the .nuxt/ it reads: an extension's
// repository lints with its own, where the console is the installed one, `…/debussy_cli/console/`.
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const NUXT = resolve(ROOT, ".nuxt");

export function generated(file, nuxt = NUXT) {
  try { return readFileSync(resolve(nuxt, file), "utf8"); }
  catch { throw new Error(`.nuxt/${file} is missing: run pnpm install (nuxt prepare writes it)`); }
}

export const importLines = (nuxt) => [...generated("imports.d.ts", nuxt).matchAll(/^export \{ (.+) \} from '(.+)';$/gm)].map(([, names, src]) => [names.split(", "), src]);

/* Nuxt UI's components and the lazy twins are excluded. */
export const componentLines = (nuxt) =>
  [...generated("components.d.ts", nuxt).matchAll(/^export const (\w+): typeof import\("(\.\.\/(?:[^"]*\/debussy_cli\/console\/)?(?:app|layers)\/[^"]+\.vue)"\)\['default'\]$/gm)].map(([, name, path]) => [name, path]);

export function layerOf(src) {
  const m = /^\.\.\/(?:.*\/debussy_cli\/console\/)?(?:layers\/(\w+)|(app))\//.exec(src);
  return m ? (m[1] ?? "shell") : null;
}

const memo = new Map();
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

export function declaredInterface(layer, root = ROOT) {
  try { return JSON.parse(readFileSync(resolve(root, "layers", layer, "interface.json"), "utf8")); } catch { return []; }
}

export const shellInterface = (root = ROOT) => JSON.parse(readFileSync(resolve(root, "app", "interface.json"), "utf8"));
