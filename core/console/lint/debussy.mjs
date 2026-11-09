// The console's architecture rules, held by ESLint (eslint.config.mjs):
//   - a component presents: it neither reads, reads again, acts nor navigates (the page orchestrates);
//   - the shell (app/) names no brick, except the layout, the front's composition root;
//   - a layer (layers/<brick>/) imports nothing from another layer, the shell nothing from a layer;
//   - a brick's page draws itself in <AppPage> (header, content, rail as slots): the shell holds its width, its header, its rail;
//   - the look lives in app/assets/css/: neither <style> nor utility class in a .vue;
//   - a session's page is built in one place, `sessionPath(session)`: its link follows its id, never its name, which archiving frees;
//   - the keyboard is one keymap, bound by the layout (ADR 0031): a brick declares its commands (its page's meta and useCommands, NavItem.keys), it binds none.
// The bricks are read from layers/: a new layer is covered without touching this file.
import { readdirSync } from "node:fs";
import { dirname, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");

/** The bricks: a folder per layer in layers/. */
export const BRICKS = readdirSync(resolve(ROOT, "layers"), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name);
const Cap = (s) => s[0].toUpperCase() + s.slice(1);

/** The calls that have an effect: read the gateway, read again, act, navigate. */
export const EFFECTS = ["$fetch", "useRequestFetch", "useGateway", "useFetch", "useLazyFetch", "useAsyncData", "useLazyAsyncData", "useNuxtData", "refreshNuxtData", "clearNuxtData",
  "navigateTo", "useRouter", "usePolling", "useAct"];
const BRICK_CALL = `CallExpression[callee.name=/^use(${BRICKS.map(Cap).join("|")})/]`;
const EFFECT_CALL = `CallExpression[callee.name=/^(${EFFECTS.map((e) => e.replace("$", "\\$")).join("|")})$/]`;

const PRESENT = "a component presents: props in, events out; the page orchestrates (reads, acts, navigation)";
const SHELL = "the shell names no brick: only app/layouts/default.vue composes their entries";

/** The keyboard is one keymap, which the layout binds (ADR 0031): a brick declares its commands, it binds no key of its own. */
export const keymapSyntax = [{ selector: "CallExpression[callee.name='defineShortcuts']",
  message: "the keyboard is one keymap, bound by the layout (ADR 0031): declare a command (definePageMeta({ commands }) and useCommands, or NavItem.keys), bind no key" }];

export const presenterSyntax = [
  { selector: EFFECT_CALL, message: PRESENT },
  { selector: BRICK_CALL, message: PRESENT },
  ...keymapSyntax,
];
export const shellSyntax = [{ selector: BRICK_CALL, message: SHELL }];

const FRAME = "a page draws itself in <AppPage>: title, meta, actions, content and rail as slots; the shell holds its width, its header and its rail";
export const pageSyntax = [
  { selector: "VElement[name='template'][parent.type='VDocumentFragment'] > VElement:not([rawName='AppPage'])", message: FRAME },
  { selector: "VElement[rawName='BasePageHeader']", message: FRAME },
];

/** The prefixes of Tailwind's utility classes: the look is described in app/assets/css/, not in a template. */
export const UTILITY_CLASSES = [
  "/^-?(m|p)[trblxyse]?-/", "/^(w|h|min-w|min-h|max-w|max-h|size)-/", "/^(gap|space)(-[xy])?-/",
  "/^(text|bg|from|via|to|fill|stroke|ring|divide|opacity|decoration|accent|caret|placeholder)-/",
  "/^(font|leading|tracking|line-clamp|indent|align|whitespace|break|hyphens)-/",
  "/^(flex|grid|col|row|order|basis|grow|shrink|justify|items|content|self|place|auto-cols|auto-rows|grid-cols|grid-rows)(-|$)/",
  "/^(inline-flex|inline-grid|inline-block|inline|block|hidden|contents|flow-root)$/", "/^(rounded|border|shadow|outline)(-|$)/",
  "/^(absolute|relative|fixed|sticky|static)$/", "/^(top|right|bottom|left|inset|z)-/",
  "/^(overflow|overscroll|object|cursor|select|pointer-events|transition|duration|ease|delay|animate|scale|rotate|translate|skew|origin)-/",
  "/^(truncate|uppercase|lowercase|capitalize|italic|underline|antialiased)$/", "/^[a-z0-9-]+:/",
];

/** Whom a path belongs to: a brick (`session`), the shell (`shell`), or nothing else of the console (null). */
function owner(path) {
  const rel = relative(ROOT, path).split(sep);
  if (rel[0] === "layers" && rel[1]) return rel[1];
  if (rel[0] === "app") return "shell";
  return null;
}

/** An import's target, as an absolute path, when it is in the console (relative, ~~/, @@/), otherwise null. */
function target(source, file) {
  if (source.startsWith(".")) return resolve(dirname(file), source);
  const m = /^(~~|@@)\/(.*)$/.exec(source);
  return m ? resolve(ROOT, m[2]) : null;
}

const layerBoundary = {
  meta: { type: "problem", docs: { description: "a layer imports nothing from another layer, the shell nothing from a layer" }, schema: [],
    messages: { other: "a layer imports nothing from the layer « {{to}} »: go through the gateway or a base/ component",
                shell: "the shell imports nothing from a layer (« {{to}} »): only the layout composes the bricks, through their composables" } },
  create(context) {
    const file = context.filename;
    const from = owner(file);
    const check = (node) => {
      const src = node.source;
      if (!src || src.type !== "Literal" || typeof src.value !== "string") return;
      const t = target(src.value, file);
      const to = t && owner(t);
      if (!to || to === "shell" || to === from) return;
      context.report({ node: src, messageId: from === "shell" ? "shell" : "other", data: { to } });
    };
    return { ImportDeclaration: check, ImportExpression: check, ExportNamedDeclaration: check, ExportAllDeclaration: check };
  },
};

/** Where the console builds a session's page: the only file allowed to write its path. */
export const SESSION_PATH_HOME = "layers/session/app/utils/sessions.ts";

const sessionLink = {
  meta: { type: "problem", docs: { description: "a session's page is sessionPath(session): its link follows its id, never its name" }, schema: [],
    messages: { path: "a session's page is `sessionPath(session)`: its link follows its id, never its name, which archiving frees (docs/GLOSSARY.md, « Party »)" } },
  create(context) {
    const check = (node, text) => { if (typeof text === "string" && text.startsWith("/sessions/")) context.report({ node, messageId: "path" }); };
    const script = {
      Literal: (node) => check(node, node.value),
      TemplateLiteral: (node) => check(node, node.quasis[0]?.value.cooked),
    };
    const services = context.sourceCode.parserServices;
    if (!services?.defineTemplateBodyVisitor) return script;
    return services.defineTemplateBodyVisitor({ ...script, VLiteral: (node) => check(node, node.value) }, script);
  },
};

export const plugin = { meta: { name: "debussy" }, rules: { "layer-boundary": layerBoundary, "session-link": sessionLink } };
