// Compiles a .vue file for a presenter's test the way Nuxt would: with Vue's own compiler, and with Nuxt's auto-imports (Vue, the
// utils, the components) read from the maps `nuxt prepare` writes in .nuxt/. A component from outside the console (Nuxt UI, NuxtLink)
// is taken from stubs.mjs. Vue itself, wherever it is imported from, first imports window.mjs: it reads `document` as it loads.
import { readFileSync, readdirSync } from "node:fs";
import { stripTypeScriptTypes } from "node:module";
import { dirname, resolve as resolvePath } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const ROOT = resolvePath(dirname(fileURLToPath(import.meta.url)), "..");
const NUXT = resolvePath(ROOT, ".nuxt");
const url = (path) => pathToFileURL(resolvePath(ROOT, path)).href;

function generated(file) {
  try { return readFileSync(resolvePath(NUXT, file), "utf8"); }
  catch { throw new Error(`.nuxt/${file} is missing: run pnpm install (nuxt prepare writes it)`); }
}

/** The composables a presenter may call: they have no effect (they only read the locale and bind the reader's zone and language; `emitConsoleEvent` tells the layers that listen, if any, and acts on nothing;
 * `useNav` only reads the shell's state (its `narrow`, which the layout sets), as `useSidebarClaim` writes it; `useSidebarClaim` only writes the shell's state, which a test reads in test/nuxt.ts's `states`; `trackCardTextSelection` only reads the browser's
 * selection and listens on `document`, as a presenter such as base/Viewer.vue does; `useReading` only watches the page with an IntersectionObserver, as Outline.vue and the card's ChangeDiff.vue do). A presenter's test
 * gets them as Nuxt would auto-import them, from the composables' maps. */
export const PURE_COMPOSABLES = new Set(["useLabel", "useTongue", "useFormat", "emitConsoleEvent", "useSidebarClaim", "useNav", "trackCardTextSelection", "useReading"]);

/** A region (`<Name>Region.vue`, ADR 0104 D3) acts: besides the pure ones it may call the composables of its layer and of the shell, which Nuxt auto-imports into it
 * (`layer-calls` keeps it from another layer's). A file outside layers/ and app/ (a test fixture) has the composables kept beside it, in `composables/`. */
const isRegion = (filename) => /Region\.vue$/.test(filename);
function regionComposables(filename, { composables }) {
  const own = /\/layers\/(\w+)\/app\//.exec(filename)?.[1];
  const names = new Map();
  for (const [name, href] of composables) {
    const src = fileURLToPath(href);
    if (src.startsWith(`${ROOT}/app/composables/`) || (own && src.startsWith(`${ROOT}/layers/${own}/app/composables/`))) names.set(name, href);
  }
  if (!own && !filename.startsWith(`${ROOT}/app/`)) {
    const dir = resolvePath(dirname(filename), "composables");
    try { for (const f of readdirSync(dir)) if (/^use\w+\.ts$/.test(f)) names.set(f.slice(0, -3), pathToFileURL(resolvePath(dir, f)).href); } catch { /* none beside it */ }
  }
  return names;
}

let maps;
/** What a .vue may name without importing it: the values of Vue and of the utils, and the components of the console; and Vue's
 * compiler. Read on the first .vue only: the other tests do not pay for it. */
async function autoImports() {
  if (maps) return maps;
  const values = new Map();
  const composables = new Map();
  for (const [, names, src] of generated("imports.d.ts").matchAll(/^export \{ (.+) \} from '(.+)';$/gm)) {
    if (/^\.\.\/(app|layers\/\w+\/app)\/composables\//.test(src)) {
      // A composable is not imported here (loading it would ask for these very maps): its names are taken as they stand.
      for (const name of names.split(", ")) {
        composables.set(name, pathToFileURL(resolvePath(NUXT, `${src}.ts`)).href);
        if (PURE_COMPOSABLES.has(name)) values.set(name, composables.get(name));   // a presenter may bind them: they read the locale, nothing else
      }
      continue;
    }
    const from = src === "vue" ? "vue" : /^\.\.\/(app|layers\/\w+\/app)\/utils\//.test(src) ? pathToFileURL(resolvePath(NUXT, `${src}.ts`)).href : null;
    if (!from) continue;
    const runtime = await import(from);
    for (const name of names.split(", ")) if (name in runtime) values.set(name, from);
  }
  values.set("useI18n", "vue-i18n");   // @nuxtjs/i18n's auto-import: the package itself (a composable gets it from test/nuxt.ts)
  const components = new Map();
  for (const [, name, path] of generated("components.d.ts").matchAll(/^export const (\w+): typeof import\("(\.\.\/(?:app|layers)\/[^"]+\.vue)"\)\['default'\]$/gm))
    components.set(name, pathToFileURL(resolvePath(NUXT, path)).href);
  const stubs = new Set(Object.keys(await import("./stubs.mjs")));
  // What a composable may use of Nuxt: the stand-ins of test/nuxt.ts.
  const nuxt = new Set(Object.keys(await import("./nuxt.ts")).filter((n) => /^(use|navigate|refresh|reload)[A-Z]/.test(n)));
  return (maps = { values, composables, nuxt, components, stubs, ...(await import("vue/compiler-sfc")) });
}

/** The imports Nuxt would add to this component: each name it uses and does not declare. */
function imports(source, filename, { values, composables, components, stubs, nuxt, compileScript, parse }, acting = new Map()) {
  const { descriptor } = parse(source, { filename });
  const declared = compileScript(descriptor, { id: filename }).bindings ?? {};
  const template = descriptor.template?.content ?? "";
  const named = new Map();
  const lines = [];
  const region = /Region\.vue$/.test(filename);   // a region reads and acts (ADR 0104 D3): all the composables, run against the stand-ins of test/nuxt.ts
  for (const word of new Set(source.match(/[A-Za-z_$][\w$]*/g))) {
    if (word in declared) continue;
    if (nuxt.has(word)) named.set(url("test/nuxt.ts"), [...(named.get(url("test/nuxt.ts")) ?? []), word]);   // `useRoute`, as a presenter may read the address
    else if (acting.has(word)) lines.push(`import { ${word} } from "${acting.get(word)}";`);   // a region's: its layer's, and the shell's
    else if ((PURE_COMPOSABLES.has(word) || region) && composables.has(word)) lines.push(`import { ${word} } from "${composables.get(word)}";`);
    else if (values.has(word)) named.set(values.get(word), [...(named.get(values.get(word)) ?? []), word]);
    else if (/^[A-Z]/.test(word) && new RegExp(`<${word}[\\s/>]`).test(template)) {
      if (components.has(word)) lines.push(`import ${word} from "${components.get(word)}";`);
      else if (stubs.has(word)) lines.push(`import { ${word} } from "${url("test/stubs.mjs")}";`);
      else throw new Error(`${filename} : <${word}> n'est ni un composant de la console (relancez nuxt prepare) ni un bouchon de test/stubs.mjs`);
    }
  }
  for (const [from, names] of named) lines.push(`import { ${names.join(", ")} } from "${from}";`);
  return lines.join("\n");
}

function compile(raw, filename, maps) {
  const { compileScript, parse } = maps;
  const source = parse(raw, { filename }).descriptor.scriptSetup ? raw : `<script setup lang="ts"></script>\n${raw}`;
  const at = parse(source, { filename }).descriptor.scriptSetup.loc.start.offset;
  const withImports = `${source.slice(0, at)}\n${imports(source, filename, maps, isRegion(filename) ? regionComposables(filename, maps) : undefined)}\n${source.slice(at)}`;
  const { content } = compileScript(parse(withImports, { filename }).descriptor, { id: filename, inlineTemplate: true });
  return stripTypeScriptTypes(content);
}

/** A composable (`composables/*.ts`) as Nuxt would build it: the auto-imports it uses (Vue, the utils, the other composables, and
 * Nuxt's own, from test/nuxt.ts) added at its head. */
function composable(raw, { values, composables, nuxt }) {
  const declared = new Set([...raw.matchAll(/^(?:export )?(?:async )?(?:function|const|let|type|interface) (\w+)/gm)].map((m) => m[1]));
  for (const [, names] of raw.matchAll(/^import \{([^}]+)\}/gm)) for (const name of names.split(",")) declared.add(name.trim().split(" ").pop());
  const named = new Map();
  for (const word of new Set(raw.match(/[A-Za-z_$][\w$]*/g))) {
    if (declared.has(word)) continue;
    const from = nuxt.has(word) ? url("test/nuxt.ts") : (values.get(word) ?? composables.get(word));
    if (from) named.set(from, [...(named.get(from) ?? []), word]);
  }
  const lines = [...named].map(([from, names]) => `import { ${names.join(", ")} } from "${from}";`);
  // Nuxt resolves `../utils/x`; node wants the extension.
  const code = stripTypeScriptTypes(raw).replace(/^(import .* from ")(\.[^"]*?)(?<!\.ts)"/gm, '$1$2.ts"');
  return `${lines.join("\n")}\n${code}`;
}

export async function load(href, context, next) {
  // A file imported `?raw` (the drawing of the curtain): its text, as Vite gives it.
  if (href.endsWith("?raw")) return { format: "module", shortCircuit: true, source: `export default ${JSON.stringify(readFileSync(fileURLToPath(href.slice(0, -4)), "utf8"))};` };
  if (href.endsWith("/node_modules/vue/index.mjs")) {
    const vue = await next(href, context);
    return { ...vue, source: `import "${url("test/window.mjs")}";\n${vue.source}` };
  }
  if (/\/composables\/[^/]+(?<!\.test)\.ts$/.test(href))
    return { format: "module", shortCircuit: true, source: composable(readFileSync(fileURLToPath(href), "utf8"), await autoImports()) };
  if (!href.endsWith(".vue")) return next(href, context);
  const filename = fileURLToPath(href);
  return { format: "module", shortCircuit: true, source: compile(readFileSync(filename, "utf8"), filename, await autoImports()) };
}

/** A package the console depends on (vue…), imported by a layer that lives outside it (an extension's, ADR 0057): looked for from the console. */
export async function resolve(specifier, context, next) {
  try { return await next(specifier, context); } catch (error) {
    if (error?.code !== "ERR_MODULE_NOT_FOUND" || /^[./]|^node:|^file:/.test(specifier)) throw error;
    return next(specifier, { ...context, parentURL: pathToFileURL(`${ROOT}/`).href });
  }
}
