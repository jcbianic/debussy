// The hooks that load the console's components and composables for the tests, in the tests' own thread: a second one would load Vue, happy-dom and
// every util again. Nuxt's auto-imports are read from the maps `nuxt prepare` writes in .nuxt/. A component from outside the console is taken from
// stubs.mjs.
import "./window.mjs";   // before Vue, which reads `document` as it loads
import { readFileSync, readdirSync, statSync } from "node:fs";
import { createRequire, registerHooks, stripTypeScriptTypes } from "node:module";
import { dirname, resolve as resolvePath } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import * as vue from "vue";
import { digest } from "../lint/cache.mjs";
import { componentLines, exported, generated, importLines } from "../lint/nuxt-maps.mjs";
import { keeper } from "./kept.mjs";

const ROOT = resolvePath(dirname(fileURLToPath(import.meta.url)), "..");
const NUXT = resolvePath(ROOT, ".nuxt");
const url = (path) => pathToFileURL(resolvePath(ROOT, path)).href;
/* The components compiled, kept from run to run. They are made with the packages installed (Vue's compiler), this file and the one that keeps them, what `~/` means to it, Node, which takes the types off, its mode, which Vue's compiler reads, and the console's folder, which their imports name. */
const TOOLS = digest(new URL(import.meta.url), new URL("./kept.mjs", import.meta.url), new URL("../tsconfig.json", import.meta.url), [generated("tsconfig.json"), process.version, process.env.NODE_ENV, ROOT]);
const kept = keeper(resolvePath(ROOT, "node_modules/.cache/debussy-vue"), TOOLS);

/* Vue's compiler, loaded for the first component that is not kept, and TypeScript with it. No source map: nothing reads it. */
const sfc = () => createRequire(import.meta.url)("vue/compiler-sfc");
const fs = { fileExists: (path) => statSync(path, { throwIfNoEntry: false })?.isFile() ?? false, readFile: kept.read };
const parse = (source, filename) => sfc().parse(source, { filename, sourceMap: false }).descriptor;
const compileScript = (descriptor, options) => sfc().compileScript(descriptor, { id: descriptor.filename, sourceMap: false, fs, ...options });

/* The composables a presenter may call, which have no effect: they read the locale, the keymap the layout provides (none: empty), the shell's state (`useNav`, `useDraftLink`; `useSidebarClaim` and `useAsideClaim` only write it, and a test reads it in test/nuxt.ts's `states`; `usePageThere` and `useCrumbsDrawn` are the server's, and do nothing here), the browser's selection, an IntersectionObserver, the size of an element they draw (`useWidth`), the frames of what they draw moving (`useFrames`) or the videos they are given. */
export const PURE_COMPOSABLES = new Set(["useLabel", "useTongue", "useFormat", "useKeyboard", "emitConsoleEvent", "useDraftLink", "useSidebarClaim", "useAsideClaim", "useRailIcons", "usePageThere", "useCrumbsDrawn", "asideFolded", "useAside", "useNav", "trackCardTextSelection", "trackCardSpotDrag", "trackCardWalkStory", "useReading", "useWidth", "useFrames", "cardZoneDraft", "cardClips"]);

/* A region (ADR 0104 D3) may also call the composables of its layer and of the shell (`layer-calls` keeps it from another layer's). A file outside layers/ and app/ (a test fixture) has the composables kept beside it, in `composables/`. */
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
/* Read on the first .vue only: the other tests do not pay for it. What a file exports is read in its text: loaded here, it would ask for these very maps. */
function autoImports() {
  if (maps) return maps;
  const values = new Map();
  const composables = new Map();
  for (const [names, src] of importLines()) {
    const file = resolvePath(NUXT, `${src}.ts`), from = pathToFileURL(file).href;
    if (/^\.\.\/(app|layers\/\w+\/app)\/composables\//.test(src)) {
      for (const name of names) {
        composables.set(name, from);
        if (PURE_COMPOSABLES.has(name)) values.set(name, from);   // a presenter may bind them: they read the locale, nothing else
      }
    } else if (src === "vue") { for (const name of names) if (name in vue) values.set(name, src); }
    else if (/^\.\.\/(app|layers\/\w+\/app)\/utils\//.test(src)) {
      const given = exported(file);
      for (const name of names) if (given.has(name)) values.set(name, from);
    }
  }
  values.set("useI18n", "vue-i18n");   // @nuxtjs/i18n's auto-import: the package itself (a composable gets it from test/nuxt.ts)
  const components = new Map();
  for (const [name, path] of componentLines())
    components.set(name, pathToFileURL(resolvePath(NUXT, path)).href);
  const stubs = exported(resolvePath(ROOT, "test/stubs.mjs"));
  const nuxt = new Set([...exported(resolvePath(ROOT, "test/nuxt.ts"))].filter((n) => /^(use|on|navigate|refresh|reload)[A-Z]/.test(n)));
  return (maps = { values, composables, nuxt, components, stubs });
}

/* What the maps hold of a component's words. With its text, it is all that a component is compiled from, and what it is kept under. */
function given(raw, filename, maps) {
  const words = [...new Set(raw.match(/[A-Za-z_$][\w$]*/g))], acting = isRegion(filename) ? regionComposables(filename, maps) : new Map();
  const held = (map) => new Map(words.filter((word) => map.has(word)).map((word) => [word, map.get?.(word) ?? null]));
  return Object.fromEntries(Object.entries({ ...maps, acting }).map(([name, map]) => [name, held(map)]));
}

function imports(source, filename, { values, composables, components, stubs, nuxt, acting }) {
  const descriptor = parse(source, filename);
  const declared = compileScript(descriptor).bindings ?? {};
  const template = descriptor.template?.content ?? "";
  const named = new Map();
  const lines = [];
  const region = /Region\.vue$/.test(filename);   // a region reads and acts (ADR 0104 D3): all the composables, run against the stand-ins of test/nuxt.ts
  for (const word of new Set(source.match(/[A-Za-z_$][\w$]*/g))) {
    if (word in declared) continue;
    if (nuxt.has(word)) named.set(url("test/nuxt.ts"), [...(named.get(url("test/nuxt.ts")) ?? []), word]);
    else if (acting.has(word)) lines.push(`import { ${word} } from "${acting.get(word)}";`);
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

function compile(raw, filename, names) {
  const source = parse(raw, filename).scriptSetup ? raw : `<script setup lang="ts"></script>\n${raw}`;
  const at = parse(source, filename).scriptSetup.loc.start.offset;
  const withImports = `${source.slice(0, at)}\n${imports(source, filename, names)}\n${source.slice(at)}`;
  return stripTypeScriptTypes(compileScript(parse(withImports, filename), { inlineTemplate: true }).content);
}

function composable(raw, { values, composables, nuxt }) {
  const declared = new Set([...raw.matchAll(/^(?:export )?(?:async )?(?:function|const|let|type|interface) (\w+)/gm)].map((m) => m[1]));
  for (const [, names] of raw.matchAll(/^import (?:type )?\{([^}]+)\}/gm)) for (const name of names.split(",")) declared.add(name.trim().split(" ").pop());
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

function load(href, context, next) {
  // A file imported `?raw` (the drawing of the curtain): its text, as Vite gives it.
  if (href.endsWith("?raw")) return { format: "module", shortCircuit: true, source: `export default ${JSON.stringify(readFileSync(fileURLToPath(href.slice(0, -4)), "utf8"))};` };
  if (/\/composables\/[^/]+(?<!\.test)\.ts$/.test(href))
    return { format: "module", shortCircuit: true, source: composable(readFileSync(fileURLToPath(href), "utf8"), autoImports()) };
  if (!href.endsWith(".vue")) return next(href, context);
  const filename = fileURLToPath(href), raw = readFileSync(filename, "utf8"), names = given(raw, filename, autoImports());
  return { format: "module", shortCircuit: true, source: kept.keep(filename, [raw, ...Object.values(names).map((map) => [...map])], () => compile(raw, filename, names)) };
}

/* What the build finds for the files of Nuxt UI, which a test draws beside the console's own: what Nuxt gives them (test/nuxt-ui.ts), its themes (`#build/ui/…`), a file by its bare path, and the
   console's icon (modules/icons), which has none it would fetch. */
function built(specifier, from) {
  if (specifier === "#imports" || specifier === "#build/app.config") return url("test/nuxt-ui.ts");
  if (specifier === "./Icon.vue") return url("app/components/UIcon.ts");
  if (specifier === "@nuxt/ui/components/Icon.vue") return "data:text/javascript,export default {}";
  const path = specifier.startsWith("#build/") ? resolvePath(NUXT, specifier.slice(7)) : specifier.startsWith(".") && from?.includes("/@nuxt/ui/") ? fileURLToPath(new URL(specifier, from)) : null;
  const file = path && ["", ".ts", ".js", "/index.js"].map((end) => path + end).find((f) => statSync(f, { throwIfNoEntry: false })?.isFile());
  return file ? pathToFileURL(file).href : null;
}

/* A package the console depends on (vue…), imported by a layer that lives outside it (an extension's, ADR 0057): looked for from the console. */
function resolve(specifier, context, next) {
  const file = built(specifier, context.parentURL);
  if (file) return next(file, context);
  try { return next(specifier, context); } catch (error) {
    if (error?.code !== "ERR_MODULE_NOT_FOUND" || /^[./]|^node:|^file:/.test(specifier)) throw error;
    return next(specifier, { ...context, parentURL: pathToFileURL(`${ROOT}/`).href });
  }
}

registerHooks({ load, resolve });
