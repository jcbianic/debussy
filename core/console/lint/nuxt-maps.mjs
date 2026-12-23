// What Nuxt knows of the console's names, read from the maps `nuxt prepare` writes in .nuxt/. Shared by test/vue-hooks.mjs and by `layer-calls`
// (lint/debussy.mjs), which reads a name's owner here instead of guessing it from a prefix. Each map takes the .nuxt/ it reads: an extension's
// repository lints with its own, where the console is the installed one, `…/debussy_cli/console/`.
import { existsSync, readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const NUXT = resolve(ROOT, ".nuxt");

export function generated(file, nuxt = NUXT) {
  try { return readFileSync(resolve(nuxt, file), "utf8"); }
  catch { throw new Error(`.nuxt/${file} is missing: run pnpm install (nuxt prepare writes it)`); }
}

export const importLines = (nuxt) => [...generated("imports.d.ts", nuxt).matchAll(/^export \{ (.+) \} from '(.+)';$/gm)].map(([, names, src]) => [names.split(", "), src]);

/* What a file exports at run time, read in its text: one name a statement, which `debussy/plain-export` holds. Nuxt's map says more: its types, and the keys of an object that goes on over lines (`label`, `icon`), which its scan takes for exports. */
export const exportsIn = (text) => new Set([
  ...[...text.matchAll(/^export (?:default )?(?:async )?(?:function\*?|const|let|class) ([\w$]+)/gm)].map(([, name]) => name),
  ...[...text.matchAll(/^export \{([^}]+)\}/gm)].flatMap(([, names]) => names.split(",").map((name) => name.trim()).filter((name) => name && !name.startsWith("type ")).map((name) => name.split(" ").pop())),
]);
/* A file that is gone since `nuxt prepare` exports nothing. */
export const exported = (path) => (existsSync(path) ? exportsIn(readFileSync(path, "utf8")) : new Set());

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
    if (!layer) continue;
    const given = exported(resolve(nuxt, `${src}.ts`));
    for (const name of names) if (given.has(name)) values.set(name, layer);
  }
  const components = new Map(componentLines(nuxt).map(([name, path]) => [name, layerOf(path)]));
  memo.set(nuxt, { values, components });
  return memo.get(nuxt);
}

export function declaredInterface(layer, root = ROOT) {
  try { return JSON.parse(readFileSync(resolve(root, "layers", layer, "interface.json"), "utf8")); } catch { return []; }
}

export const shellInterface = (root = ROOT) => JSON.parse(readFileSync(resolve(root, "app", "interface.json"), "utf8"));
