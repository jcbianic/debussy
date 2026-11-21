// The console's architecture rules, held by ESLint (eslint.config.mjs):
//   - a component presents: it neither reads, reads again, acts nor navigates (the page orchestrates);
//   - the shell (app/) names no brick, except the layout, the front's composition root;
//   - a layer (layers/<brick>/) imports nothing from another layer, the shell nothing from a layer;
//   - a layer calls neither the composable (`use<Other>`) nor the component (`<Other…>`) of another layer: Nuxt auto-imports them
//     into every layer, so they would pass the rule above without an `import`; except the session layer's components (SHARED_COMPONENTS
//     below);
//   - a brick's page draws itself in <AppPage> (header, content, rail as slots): the shell holds its width, its header, its rail;
//   - the look lives in app/assets/css/: neither <style> nor utility class in a .vue;
//   - a session's page is built in one place, `sessionPath(session)`: its link follows its id, never its name, which archiving frees;
//   - no text written in a template: it is a message of the catalogues (ADR 0073), except in the folders not migrated yet (I18N_PENDING);
//   - a layer's messages are its own: a key of another layer's is refused as its composable is (layer-calls);
//   - only utils/format.ts reads a time zone (`debussy/time-zone`): the rest formats through `useFormat()`;
//   - the keyboard is one keymap, bound by the layout (ADR 0031): a brick declares its commands (its page's meta and useCommands, NavItem.keys), it binds none.
// The bricks are read from layers/: a new layer is covered without touching this file.
import { readdirSync } from "node:fs";
import { dirname, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");

/** The folders whose templates `no-raw-text` does not read yet, one per line, sorted: the console is migrated a folder at a time (ADR 0073),
 * each ticket takes its folder off this list, and the last one empties it. It only shrinks. A path under one of them is exempt. */
export const I18N_PENDING = [
  "app/pages",
  "e2e/probe/debussy_probe/console",
  "layers/account",
  "layers/board/app/components/board/Definition.vue",
  "layers/board/app/components/board/Recruits.vue",
  "layers/board/app/pages/instance/boards/[id].vue",
  "layers/card/app/components/card/ArtifactAuthor.vue",
  "layers/card/app/components/card/ArtifactPage.vue",
  "layers/card/app/components/card/ArtifactSource.vue",
  "layers/card/app/components/card/ArtifactTalk.vue",
  "layers/card/app/components/card/Captures.vue",
  "layers/card/app/components/card/ChangeDiff.vue",
  "layers/card/app/components/card/ChangeFiles.vue",
  "layers/card/app/components/card/ChangeQueue.vue",
  "layers/card/app/components/card/Changes.vue",
  "layers/card/app/components/card/CostSplit.vue",
  "layers/card/app/components/card/Course.vue",
  "layers/card/app/components/card/Dag.vue",
  "layers/card/app/components/card/DagBox.vue",
  "layers/card/app/components/card/DagList.vue",
  "layers/card/app/components/card/DagTrail.vue",
  "layers/card/app/components/card/Dashboard.vue",
  "layers/card/app/components/card/DecidePanel.vue",
  "layers/card/app/components/card/Decisions.vue",
  "layers/card/app/components/card/Expected.vue",
  "layers/card/app/components/card/Outline.vue",
  "layers/card/app/components/card/Pieces.vue",
  "layers/card/app/components/card/PrototypeProposal.vue",
  "layers/card/app/components/card/QuestionAnswered.vue",
  "layers/card/app/components/card/QuestionHead.vue",
  "layers/card/app/components/card/QuestionSteps.vue",
  "layers/card/app/components/card/Questionnaire.vue",
  "layers/card/app/components/card/RailQuality.vue",
  "layers/card/app/components/card/RecapText.vue",
  "layers/card/app/components/card/Relations.vue",
  "layers/card/app/components/card/RelationsInstruments.vue",
  "layers/card/app/components/card/RelationsReplay.vue",
  "layers/card/app/components/card/RelationsSummary.vue",
  "layers/card/app/components/card/Timeline.vue",
  "layers/card/app/components/card/VersionRow.vue",
  "layers/card/app/components/card/VersionStage.vue",
  "layers/card/app/components/card/Versions.vue",
  "layers/card/app/components/card/Waiting.vue",
  "layers/card/app/pages/cards/[id]/artifacts/[type]/[n].vue",
  "layers/host",
  "layers/instance",
  "layers/queue",
];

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

/** A component's name as Nuxt registers it: `session-link` is `SessionLink`, and `lazy-session-link`, its lazy twin, `LazySessionLink`
 * (a component is its layer's whether it is drawn lazily or not). */
const pascal = (name) => name.replace(/(^|-)([a-z])/g, (_, __, c) => c.toUpperCase());
const eager = (name) => name.replace(/^Lazy(?=[A-Z])/, "");

/** The layers whose components any layer may draw (their composables stay their own). AGENTS.md: « a session is shown only through the
 * `components/session/` components (another brick's layer draws `<SessionLink>`) », so `<SessionLink>`, `<SessionStatus>` and the rest. */
const SHARED_COMPONENTS = ["session"];

// What this rule holds is what D11 words: the auto-imports, `use<Other>(…)` and `<Other…>` (a layer's own name, up to a plural, and its
// lazy twin). It does not see an explicit `import`, from a path (`layer-boundary`) or from `#components` / `#imports`, nor
// `resolveComponent("…")`, nor a function kept in a variable: they are not auto-imports.
/** The calls that take a message key: `t`, `$t` (a template's), and the marker `tk`. */
const MESSAGE_CALLS = ["t", "$t", "tk"];

const layerCalls = {
  meta: { type: "problem", docs: { description: "a layer calls neither the composable nor the component of another layer" }, schema: [],
    messages: { composable: "a layer calls no composable of another layer: « {{name}} » is the layer « {{to}} »'s, which Nuxt auto-imports without an `import`; share it as a base/ composable, or go through the gateway",
                component: "a layer draws no component of another layer: « <{{name}}> » is the layer « {{to}} »'s, which Nuxt auto-imports without an `import`; share it as a base/ component (props in, events out)",
                key: "a layer uses no message of another layer: « {{name}} » is the layer « {{to}} »'s; a layer's messages are its own (under its prefix), or the shell's (`shell.`)" } },
  create(context) {
    const others = BRICKS.filter((b) => b !== owner(context.filename));   // the config scopes this rule to layers/
    const named = (name, before, after) => others.find((b) => new RegExp(`^${before}${Cap(b)}${after}`).test(name));
    const script = {
      CallExpression(node) {
        const name = node.callee.type === "Identifier" ? node.callee.name : "";
        const to = named(name, "use", "s?(?=[A-Z]|$)");
        if (to) context.report({ node, messageId: "composable", data: { name, to } });
        const key = MESSAGE_CALLS.includes(name) && node.arguments[0]?.type === "Literal" ? node.arguments[0].value : null;
        if (typeof key === "string") foreign(node, key);
      },
    };
    const foreign = (node, key) => {   // a message key is `<layer>.…`: only the layer's own, or the shell's
      const to = others.find((b) => key.startsWith(`${b}.`));
      if (to) context.report({ node, messageId: "key", data: { name: key, to } });
    };
    const element = (node) => {
      const keypath = node.startTag.attributes.find((a) => !a.directive && a.key.name === "keypath");
      if (keypath?.value) foreign(keypath, keypath.value.value);
      const name = pascal(node.rawName);
      const to = named(eager(name), "", "(?=[A-Z])");
      if (to && !SHARED_COMPONENTS.includes(to)) context.report({ node, messageId: "component", data: { name, to } });
    };
    const services = context.sourceCode.parserServices;
    if (!services?.defineTemplateBodyVisitor) return script;
    return services.defineTemplateBodyVisitor({ ...script, VElement: element }, script);
  },
};

/** Where the console builds a session's page: the only file allowed to write its path. */
export const SESSION_PATH_HOME = "layers/session/app/utils/sessions.ts";

/** The prefixes of a session's page, the current one and the old one (redirected, but a link written by hand to it would be unguarded). */
const SESSION_PATHS = ["/observability/sessions/", "/sessions/"];

const sessionLink = {
  meta: { type: "problem", docs: { description: "a session's page is sessionPath(session): its link follows its id, never its name" }, schema: [],
    messages: { path: "a session's page is `sessionPath(session)`: its link follows its id, never its name, which archiving frees (docs/GLOSSARY.md, « Party »)" } },
  create(context) {
    const check = (node, text) => { if (typeof text === "string" && SESSION_PATHS.some((p) => text.startsWith(p))) context.report({ node, messageId: "path" }); };
    const script = {
      Literal: (node) => check(node, node.value),
      TemplateLiteral: (node) => check(node, node.quasis[0]?.value.cooked),
    };
    const services = context.sourceCode.parserServices;
    if (!services?.defineTemplateBodyVisitor) return script;
    return services.defineTemplateBodyVisitor({ ...script, VLiteral: (node) => check(node, node.value) }, script);
  },
};

/** Where the console reads a time zone: the only file allowed to (the functions there receive the zone; `useFormat()` binds the reader's). */
export const TIME_ZONE_HOME = "app/utils/format.ts";

const LOCAL_DATE = new Set(["getHours", "getMinutes", "getSeconds", "getDate", "getDay", "getMonth", "getFullYear", "getTimezoneOffset",
  "setHours", "setMinutes", "setSeconds", "setDate", "setMonth", "setFullYear", "toLocaleString", "toLocaleDateString", "toLocaleTimeString"]);

// What it sees: `Intl.DateTimeFormat`, a `timeZone` property, `toLocale{,Date,Time}String` and the local accessors of `Date`, in a script
// or in a template. `toISOString` and the UTC accessors do not depend on the zone and are allowed. What it does not see: a string cut
// out of a timestamp (`at.slice(0, 10)`), which only the review holds.
const timeZone = {
  meta: { type: "problem", docs: { description: "only utils/format.ts reads a time zone" }, schema: [],
    messages: { zone: "only app/utils/format.ts reads a time zone: format with `useFormat()` (or the functions of utils/format.ts, given the zone), never `{{what}}`" } },
  create(context) {
    const report = (node, what) => context.report({ node, messageId: "zone", data: { what } });
    const name = (node) => (node.type === "Identifier" ? node.name : node.type === "Literal" ? String(node.value) : "");
    const script = {
      MemberExpression(node) {
        const prop = name(node.property);
        if (node.object.type === "Identifier" && node.object.name === "Intl" && prop === "DateTimeFormat") report(node, "Intl.DateTimeFormat");
        else if (LOCAL_DATE.has(prop)) report(node, prop);
      },
      Property(node) { if (!node.computed && name(node.key) === "timeZone" || node.computed && node.key.type === "Literal" && node.key.value === "timeZone") report(node, "timeZone"); },
    };
    const services = context.sourceCode.parserServices;
    if (!services?.defineTemplateBodyVisitor) return script;
    return services.defineTemplateBodyVisitor(script, script);
  },
};

export const plugin = { meta: { name: "debussy" }, rules: { "layer-boundary": layerBoundary, "layer-calls": layerCalls, "session-link": sessionLink, "time-zone": timeZone } };
