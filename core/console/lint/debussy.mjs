// The console's architecture rules, held by ESLint (eslint.config.mjs). Their messages say what each one holds.
// The bricks are read from layers/: a new layer is covered without touching this file.
import { readdirSync } from "node:fs";
import { dirname, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { compileScript, parse } from "vue/compiler-sfc";
import { declaredInterface, exportsIn, owners, shellInterface } from "./nuxt-maps.mjs";

export const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");

/* Punctuation, figures and symbols alone are not text. */
export const RAW_TEXT = {
  attributes: { "/.+/": ["title", "aria-label", "aria-placeholder", "aria-roledescription", "aria-valuetext", "label", "placeholder", "description", "alt"] },
  ignorePattern: "^[\\s\\d\\p{P}\\p{S}]*$",
};
export const BRICKS = readdirSync(resolve(ROOT, "layers"), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name);
const Cap = (s) => s[0].toUpperCase() + s.slice(1);

export const EFFECTS = ["$fetch", "useRequestFetch", "useServerFetch", "useGateway", "useFetch", "useLazyFetch", "useAsyncData", "useLazyAsyncData", "useRead", "useNuxtData", "refreshNuxtData", "clearNuxtData",
  "navigateTo", "useRouter", "useLead", "usePolling", "useAct"];
const brickCall = (names) => `CallExpression[callee.name=/^(${names})/]`;
const USES = `use(${BRICKS.map(Cap).join("|")})`, READS = `(${BRICKS.join("|")})Reads$`;
const BRICK_CALL = brickCall(`${USES}|${READS}`);
const EFFECT_CALL = `CallExpression[callee.name=/^(${EFFECTS.map((e) => e.replace("$", "\\$")).join("|")})$/]`;

const PRESENT = "a component presents: props in, events out; the page orchestrates (reads, acts, navigation)";
const SHELL = "the shell names no brick: only app/layouts/default.vue composes their entries, and what a page needs first is asked in app/plugins/first.server.ts and in the Home's meta";
/* What the server asks before it draws (ADR 0126 D5) is named there: a brick's `<brick>Reads`, nothing else of it. */
export const READS_FIRST = ["app/plugins/first.server.ts", "app/pages/index.vue"];

export const keymapSyntax = [{ selector: "CallExpression[callee.name='defineShortcuts']",
  message: "the keyboard is one keymap, bound by the layout (ADR 0031): declare a command (definePageMeta({ commands }) and useCommands, or NavItem.keys), bind no key" }];

/* A fold's name is a literal (ADR 0086): an extension that observes the console reads the names from its sources, and `:name` has none to read. */
export const foldSyntax = [{ selector: "VElement[rawName='BaseFold'] > VStartTag > VAttribute[directive=true][key.name.name='bind'][key.argument.name='name']",
  message: "a fold's name is a literal (ADR 0086): write name=\"<layer>-<place>-<what>\", never :name" }];

// Between a server draw and hydration the clock moves: a presenter reads the time it is given.
const CLOCK = "a component draws the page's time from the page's clock: take it as a prop, best the getter `clock` (the page's `() => now.value`, of useNow) read in computeds, so a tick that changes no word draws nothing; never `Date.now()`, which moves between the server's render and the browser's";
export const presenterSyntax = [
  ...foldSyntax,
  { selector: EFFECT_CALL, message: PRESENT },
  { selector: "CallExpression[callee.object.name='Date'][callee.property.name='now']", message: CLOCK },
  { selector: BRICK_CALL, message: PRESENT },
  ...keymapSyntax,
];
export const regionSyntax = [
  ...foldSyntax,
  { selector: EFFECT_CALL, message: "a region acts through its layer's composables (use<Brick><Name>), never the gateway, a read or a navigation itself" },
  ...keymapSyntax,
];
export const shellSyntax = [{ selector: BRICK_CALL, message: SHELL }, ...foldSyntax];
export const readsFirstSyntax = [{ selector: brickCall(USES), message: SHELL }, ...foldSyntax];

const FRAME = "a page draws itself in <AppPage>: title, meta, actions, content and rail as slots; the shell holds its width, its header and its rail";
export const pageSyntax = [
  ...foldSyntax,
  { selector: "VElement[name='template'][parent.type='VDocumentFragment'] > VElement:not([rawName='AppPage'])", message: FRAME },
  { selector: "VElement[rawName='BasePageHeader']", message: FRAME },
];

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

function owner(path) {
  const rel = relative(ROOT, path).split(sep);
  if (rel[0] === "layers" && rel[1]) return rel[1];
  if (rel[0] === "app") return "shell";
  return null;
}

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

/* A name written with hyphens, as Vue reads it: that of a bound attribute (`:is-mine`), and that of a tag. */
export const camel = (name) => name.replace(/-(\w)/g, (_, c) => c.toUpperCase());
export const pascal = (tag) => camel(`-${tag}`);
/* A lazy twin (`LazySessionLink`) is its component's layer's too. */
export const eager = (name) => name.replace(/^Lazy(?=[A-Z])/, "");

// Sees the auto-imports of another layer, called, referred to or drawn (its lazy twin too). Not an explicit `import`, `#components` / `#imports`,
// `resolveComponent("…")` nor a function kept in a variable: they are not auto-imports.
const MESSAGE_CALLS = ["t", "$t", "tk"];

const layerCalls = {
  meta: { type: "problem", docs: { description: "a layer names nothing of another layer that the other's interface.json does not list" },
    // `interfaces`: a layer's list instead of its interface.json (lint/interface.test.mjs measures with none). `extension`: an extension's repository
    // (ADR 0104 D1): the names come from the .nuxt/ of the application that lints, and its layer takes only app/interface.json.
    schema: [{ type: "object", properties: { interfaces: { type: "object" }, extension: { type: "boolean" } }, additionalProperties: false }],
    messages: { offered: "an extension's layer names nothing of the console's but what it offers: « {{name}} » is the {{to}}'s and is not in `app/interface.json` (a brick's layer offers nothing to an extension)",
                name: "a layer names nothing of another layer's but its interface: « {{name}} » is the layer « {{to}} »'s and `layers/{{to}}/interface.json` does not list it; Nuxt auto-imports it without an `import`; share it as a base/ name, or go through the gateway, or list it there if it must be shared",
                component: "a layer draws no component of another layer's but its interface: « <{{name}}> » is the layer « {{to}} »'s and `layers/{{to}}/interface.json` does not list it; Nuxt auto-imports it without an `import`; share it as a base/ component (props in, events out), or list it there",
                key: "a layer uses no message of another layer: « {{name}} » is the layer « {{to}} »'s; a layer's messages are its own (under its prefix), or the shell's (`shell.`)" } },
  create(context) {
    const extension = context.options[0]?.extension === true;
    const mine = extension ? null : owner(context.filename);
    const others = BRICKS.filter((b) => b !== mine);
    const listed = (layer) => context.options[0]?.interfaces?.[layer] ?? declaredInterface(layer);
    const offered = extension ? shellInterface() : [];
    const { values, components } = owners(extension ? resolve(context.cwd, ".nuxt") : undefined);
    const unlisted = (name, map) => {
      const to = map.get(name);
      if (extension) return to && !(to === "shell" && offered.includes(name)) ? to : null;
      return to && to !== "shell" && to !== mine && !listed(to).includes(name) ? to : null;
    };
    const value = (node, name) => {
      const to = unlisted(name, values);
      if (to) context.report({ node, messageId: extension ? "offered" : "name", data: { name, to } });
    };
    const foreign = (node, key) => {
      const to = others.find((b) => key.startsWith(`${b}.`));
      if (to) context.report({ node, messageId: "key", data: { name: key, to } });
    };
    const script = {
      "Program:exit"() {   // Names the script uses and declares nowhere: unresolved, or resolved to a global that Nuxt's config declares for its auto-imports.
        const global = context.sourceCode.scopeManager.globalScope;
        for (const ref of [...global.through, ...global.variables.filter((v) => v.defs.length === 0).flatMap((v) => v.references)]) if (!ref.isTypeReference || ref.isValueReference) value(ref.identifier, ref.identifier.name);   // a type is no call: the interface lists no type (ADR 0104 D2)
      },
      CallExpression(node) {
        const name = node.callee.type === "Identifier" ? node.callee.name : "";
        const key = MESSAGE_CALLS.includes(name) && node.arguments[0]?.type === "Literal" ? node.arguments[0].value : null;
        if (typeof key === "string") foreign(node, key);
      },
    };
    const element = (node) => {
      const keypath = node.startTag.attributes.find((a) => !a.directive && a.key.name === "keypath");
      if (keypath?.value) foreign(keypath, keypath.value.value);
      const name = pascal(node.rawName);
      const tag = components.has(name) ? name : eager(name);
      const to = unlisted(tag, components);
      if (to) context.report({ node, messageId: extension ? "offered" : "component", data: { name, to } });
    };
    // A template name that no `v-for` nor slot declares may be the script's: a prop, or a `<script setup>` binding.
    let bindings;
    const declared = (name) => {
      const descriptor = parse(context.sourceCode.text, { filename: context.filename }).descriptor;
      bindings ??= descriptor.script || descriptor.scriptSetup ? compileScript(descriptor, { id: context.filename }).bindings ?? {} : {};
      return name in bindings;
    };
    const expression = (node) => { for (const ref of node.references) if (!ref.variable && !(unlisted(ref.id.name, values) && declared(ref.id.name))) value(ref.id, ref.id.name); };
    const services = context.sourceCode.parserServices;
    if (!services?.defineTemplateBodyVisitor) return script;
    return services.defineTemplateBodyVisitor({ CallExpression: script.CallExpression, VElement: element, VExpressionContainer: expression }, script);
  },
};

/* `layer-calls` and the dead exports' test read a file's exports in its text (`exportsIn`): the parser says here which ones that reading misses. */
const plainExport = {
  meta: { type: "problem", docs: { description: "an export is written in a form `exportsIn` reads" }, schema: [],
    messages: { missed: "`exportsIn` (lint/nuxt-maps.mjs) reads no « {{name}} » in this export, so neither `layer-calls` nor the dead exports' test would hold it: write `export` at the start of a line, and one name a statement" } },
  create(context) {
    const read = exportsIn(context.sourceCode.text);
    const check = (node, name) => { if (!read.has(name)) context.report({ node, messageId: "missed", data: { name } }); };
    return {
      ExportAllDeclaration(node) { if (node.exportKind !== "type") check(node, "*"); },
      ExportDefaultDeclaration(node) { if (node.declaration.id) check(node, node.declaration.id.name); },
      ExportNamedDeclaration(node) {
        if (node.exportKind === "type") return;
        for (const { exportKind, exported } of node.specifiers) if (exportKind !== "type") check(node, exported.name ?? exported.value);
        for (const v of node.declaration ? context.sourceCode.getDeclaredVariables(node.declaration) : []) if (v.scope.type === "module") check(node, v.name);
      },
    };
  },
};

/* Props, each `defineModel` and each event. */
export const NARROW = 20;

/* A debt, which only shrinks: a count that grows fails, and so does one that falls (lower it here) or is back under NARROW (remove it). */
export const WIDE = {
  BaseCardTile: 21, BaseColumns: 23,
  AgentRail: 23,
  BoardAgentPanel: 23, BoardSteward: 24, BoardStewardsPanel: 23,
  CardArtifactPage: 31, CardDashboard: 58, CardRail: 28, CardTalk: 27,
};

/* Why each WIDE entry is there (AGENTS.md). The first eight are the ones ADR 0104 D4 counted when it set the bound; the three marked « measured » were over it too when `narrow-interface` first ran. */
export const WHY = {
  BaseCardTile: "measured, not named by ADR 0104 D4: 21 entries when `narrow-interface` first ran; cut it where it does two things, or lower the count",
  BaseColumns: "measured, not named by ADR 0104 D4: 22 entries when `narrow-interface` first ran, 23 with `owed` (card 475), `board` out and `lanes` in (card 597); cut it where it does two things, or lower the count",
  AgentRail: "ADR 0104 D4 (the agent's Rail, 23): a region per fold of the agent's rail cuts it",
  BoardAgentPanel: "measured, not named by ADR 0104 D4: 23 entries when `narrow-interface` first ran; cut it where it does two things, or lower the count",
  BoardSteward: "ADR 0104 D4 (Steward, 27, 31 with the evolution mode, now 24 since it moved to the board's menu, card 669): cut where the panel's head, side and conversation are separate presenters",
  BoardStewardsPanel: "ADR 0104 D4 (StewardsPanel, 32, now 23, 25 before card 470 gave the routines a panel of their own): cut by a region of the activity",
  CardArtifactPage: "ADR 0104 D4 (ArtifactPage, 46, now 42 with CardFeedbackRegion, card 349, now 31 since `latest` went to CardVersionTools, card 627): cut by a region per form of artifact",
  CardDashboard: "ADR 0104 D4 (Dashboard, 94, now 58 with CardVerdictRegion, card 560, and CardPiecesRegion, card 650): each region of T8-T10 lowers it",
  CardRail: "ADR 0104 D4 (Rail, 39, 35 with CardFeedbackRegion, card 349, now 31 with its feedback fold a slot of the page, card 415, now 28 with CardHandlerRegion): cut by a region per fold",
  CardTalk: "ADR 0104 D4 (Talk, 25, now 27 with the joined conversation's passage): kept until `CardTalkRegion` takes the tab's acts (T6)",
};

function componentName(file) {
  const parts = relative(ROOT, file).split(sep);
  const name = parts.at(-1).replace(/\.vue$/, "");
  const dir = parts.at(-2);
  const prefix = pascal(dir);
  return parts.includes("components") && dir !== "components" && !name.startsWith(prefix) ? prefix + name : name;
}

function members(node) {
  const arg = node.typeArguments?.params[0] ?? node.typeParameters?.params[0];
  if (arg) return arg.type === "TSTypeLiteral" ? arg.members.length : null;
  const first = node.arguments[0];
  if (!first) return 0;
  return first.type === "ArrayExpression" ? first.elements.length : first.type === "ObjectExpression" ? first.properties.length : null;
}

const narrowInterface = {
  meta: { type: "problem", docs: { description: "a component takes at most NARROW entries: props, models and events" },
    schema: [{ type: "object", properties: { wide: { type: "object" } }, additionalProperties: false }],
    messages: { over: "a component takes {{narrow}} entries at most (props, models, events): « {{name}} » takes {{count}}; cut it where it does two things, or, as a debt, list it in WIDE (lint/debussy.mjs) at {{count}}",
                grown: "« {{name}} » takes {{count}} entries and WIDE holds {{pinned}}: a debt does not grow; cut the component",
                shrunk: "« {{name}} » takes {{count}} entries and WIDE holds {{pinned}}: lower it to {{count}} in WIDE (lint/debussy.mjs)",
                home: "« {{name}} » takes {{count}} entries, under {{narrow}}: remove it from WIDE (lint/debussy.mjs)",
                unread: "the entries of « {{name}} » are not written in place: declare props and events as a literal, so that they can be counted" } },
  create(context) {
    const wide = context.options[0]?.wide ?? WIDE;
    const name = componentName(context.filename);
    let count = 0, unread = false;
    const add = (n) => { if (n === null) unread = true; else count += n; };
    return {
      CallExpression(node) {
        const callee = node.callee.type === "Identifier" ? node.callee.name : "";
        if (callee === "defineModel") count += 1;
        else if (callee === "defineEmits") add(members(node));
        else if (callee === "defineProps") add(members(node));
      },
      "Program:exit"(program) {
        const data = { name, count, narrow: NARROW, pinned: wide[name] };
        const report = (messageId) => context.report({ node: program, messageId, data });
        if (unread) return report("unread");
        if (name in wide) {
          if (count <= NARROW) report("home");
          else if (count > wide[name]) report("grown");
          else if (count < wide[name]) report("shrunk");
        } else if (count > NARROW) report("over");
      },
    };
  },
};

export const SESSION_PATH_HOME = "layers/session/app/utils/sessions.ts";

/* The old one is redirected, but a link written by hand to it would be unguarded. */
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

export const TIME_ZONE_HOME = "app/utils/format.ts";

const LOCAL_DATE = new Set(["getHours", "getMinutes", "getSeconds", "getDate", "getDay", "getMonth", "getFullYear", "getTimezoneOffset",
  "setHours", "setMinutes", "setSeconds", "setDate", "setMonth", "setFullYear", "toLocaleString", "toLocaleDateString", "toLocaleTimeString"]);

// Sees `Intl.DateTimeFormat`, a `timeZone` property, `toLocale{,Date,Time}String` and the local accessors of `Date`, in a script or a template.
// `toISOString` and the UTC accessors do not depend on the zone. Does not see a string cut out of a timestamp (`at.slice(0, 10)`): the review holds
// it.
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

export const DIRECTOR_HOME = "app/utils/role.ts";

// A Director is `director` (anonymous) or `director:alice` (named): comparing the key with `"director"` is true for the first and false for the
// second. Does not see a key held in a variable of another name: the review holds it.
const WHO = new Set(["actor", "sender", "requester"]);
const directorPredicate = {
  meta: { type: "problem", docs: { description: "a Director is recognised by isDirectorKey, not by an equality" }, schema: [],
    messages: { equal: "a Director may be named (`director:alice`): ask `isDirectorKey(key)` (app/utils/role.ts), never compare `{{who}}` with \"director\" (ADR 0102)" } },
  create(context) {
    const who = (n) => (n.type === "MemberExpression" && !n.computed && n.property.type === "Identifier" ? n.property.name : n.type === "Identifier" ? n.name : "");
    const director = (n) => n.type === "Literal" && n.value === "director";
    const script = {
      BinaryExpression(node) {
        if (!["===", "!==", "==", "!="].includes(node.operator)) return;
        for (const [a, b] of [[node.left, node.right], [node.right, node.left]]) {
          if (director(b) && WHO.has(who(a))) { context.report({ node, messageId: "equal", data: { who: who(a) } }); return; }
        }
      },
    };
    const services = context.sourceCode.parserServices;
    if (!services?.defineTemplateBodyVisitor) return script;
    return services.defineTemplateBodyVisitor(script, script);
  },
};

export const READ_HOME = "app/composables/useRead.ts";

// Nuxt reads a key again on the server each time a component asks for it: a layout header drawn with one answer and a page read writing another into
// the payload hydrate onto other text. `useRead` reads a key once per request; a bare `useAsyncData` or `useFetch` would not.
const NUXT_READS = new Set(["useAsyncData", "useLazyAsyncData", "useFetch", "useLazyFetch"]);
const oneRead = {
  meta: { type: "problem", docs: { description: "a read goes through useRead" }, schema: [],
    messages: { bare: "read through `useRead` (app/composables/useRead.ts), never `{{name}}`: on the server, a key read once in a request is not read again in it" } },
  create(context) {
    return {
      CallExpression(node) {
        if (node.callee.type === "Identifier" && NUXT_READS.has(node.callee.name)) context.report({ node, messageId: "bare", data: { name: node.callee.name } });
      },
    };
  },
};

export const TOAST_HOME = "app/composables/useNotify.ts";

// One voice for a toast (card 633): its duration, colour and icon are decided in useNotify, so no two places disagree.
const oneToast = {
  meta: { type: "problem", docs: { description: "a toast goes through useNotify" }, schema: [],
    messages: { bare: "say it through `useNotify` (app/composables/useNotify.ts), never `useToast`: it alone decides how long a toast stays and how it looks" } },
  create(context) {
    return {
      CallExpression(node) {
        if (node.callee.type === "Identifier" && node.callee.name === "useToast") context.report({ node, messageId: "bare" });
      },
    };
  },
};

export const COMPOSER_HOME = "app/components/base/Composer.vue";

// Text the Director writes goes through `<BaseComposer>`. `data-editor` marks the exception, a file edited as such (a TOML definition, a SKILL.md, an
// agent's document): the mark declares it, the review weighs it.
const oneComposer = {
  meta: { type: "problem", docs: { description: "a text is written in <BaseComposer>, not in a bare text area" }, schema: [],
    messages: { bare: "write text in `<BaseComposer>` (mode=\"form\" in a form), not in a bare `<{{name}}>`; a file edited as such is marked `data-editor`" } },
  create(context) {
    const services = context.sourceCode.parserServices;
    if (!services?.defineTemplateBodyVisitor) return {};
    const marked = (node) => node.startTag.attributes.some((a) => !a.directive && a.key.name === "data-editor");
    return services.defineTemplateBodyVisitor({
      VElement(node) {
        if (/^(u-?)?textarea$/i.test(node.rawName) && !marked(node)) context.report({ node, messageId: "bare", data: { name: node.rawName } });
      },
    });
  },
};

/* A server draws no `:value` on a <select>: the browser shows the first choice, a false one, until the page lives. `v-model` it draws. */
const selectModel = {
  meta: { type: "problem", docs: { description: "a <select> says its choice by v-model" }, schema: [],
    messages: { bare: "the server does not draw `:value` on a <select>, which shows its first choice until the page lives: write `v-model`, on a writable computed where the choice is a prop's" } },
  create(context) {
    const services = context.sourceCode.parserServices;
    if (!services?.defineTemplateBodyVisitor) return {};
    return services.defineTemplateBodyVisitor({ "VElement[name='select'] > VStartTag > VAttribute[key.argument.name='value']"(node) { context.report({ node, messageId: "bare" }); } });
  },
};

// Tailwind emits the theme of the Nuxt UI components the sources name (`ui.experimental.componentDetection`, nuxt.config.ts): a name
// composed (`U${kind}`, `"U" + kind`, `u-${kind}`) escapes the detection, and its component would be drawn without its styles. What it
// does not see: a name held whole in data and composed elsewhere, which the review holds.
const U_PREFIX = /^(U([A-Z][A-Za-z]*)?|u-([a-z]+-)*)$/;
const uNamedWhole = {
  meta: { type: "problem", docs: { description: "a Nuxt UI component is named whole" }, schema: [],
    messages: { composed: "name a Nuxt UI component whole (`UButton`), never composed: Tailwind emits the styles of the components the sources name (componentDetection, nuxt.config.ts)" } },
  create(context) {
    const script = {
      TemplateLiteral(node) {
        if (node.expressions.length && U_PREFIX.test(node.quasis[0].value.cooked ?? "")) context.report({ node, messageId: "composed" });
      },
      BinaryExpression(node) {
        if (node.operator === "+" && node.left.type === "Literal" && typeof node.left.value === "string" && U_PREFIX.test(node.left.value)) context.report({ node, messageId: "composed" });
      },
    };
    const services = context.sourceCode.parserServices;
    if (!services?.defineTemplateBodyVisitor) return script;
    return services.defineTemplateBodyVisitor(script, script);
  },
};

// A scroll a gesture asks for lands at once (ADR 0126): a smooth one took .3 to 1.5 s, by how far it went, and nothing shortens it.
const scrollAtOnce = {
  meta: { type: "problem", docs: { description: "a scroll lands at once" }, schema: [],
    messages: { smooth: "scroll at once, never `smooth`: the glide takes .3 to 1.5 s, by how far it goes, and nothing shortens it" } },
  create(context) {
    const script = { Literal(node) { if (node.value === "smooth") context.report({ node, messageId: "smooth" }); } };
    const services = context.sourceCode.parserServices;
    return services?.defineTemplateBodyVisitor ? services.defineTemplateBodyVisitor(script, script) : script;
  },
};

/* What leads whoever comes, wherever they were going: the door, the invitation that leads past it, and what sends to the door. */
export const DOOR = ["app/pages/login.vue", "app/pages/welcome.vue", "app/middleware/director.global.ts"];

// While the gateway answers a gesture its reader may go elsewhere, and `navigateTo` would take them away from there. Read on the ways a function's code may take: a branch does not
// wait for what another waits for. Does not see a navigation kept under another name (`const open = () => navigateTo("/")`): the review holds it.
const leadWhoStayed = {
  meta: { type: "problem", docs: { description: "after a wait, a gesture leads only who is still on its page" }, schema: [],
    messages: { gone: "the reader may have gone elsewhere during the wait: note the page as the gesture is sent (`const go = lead()`, `lead` being `useLead()` in the setup), then `await go(…)`, which leads only who is still there",
                late: "`{{name}}()` notes the page the gesture is sent from: call it before the first wait, after which the reader may be on another" } },
  create(context) {
    const waited = new Set();   // the segments of code (ESLint's) a wait may come before
    const outer = [];
    let open = new Set();   // those of the function being read
    const madeBy = (id) => context.sourceCode.getScope(id).references.find((r) => r.identifier === id)?.resolved?.defs[0]?.node.init?.callee?.name;
    const gone = (node) => context.report({ node, messageId: "gone" });
    const script = {
      onCodePathStart(path, node) {
        outer.push(open);
        open = new Set();
        if (["then", "catch", "finally"].includes(node.parent?.callee?.property?.name)) waited.add(path.initialSegment);   // what a promise calls once it is over
      },
      onCodePathEnd() { open = outer.pop(); },
      onCodePathSegmentStart(segment) { open.add(segment); if (segment.prevSegments.some((s) => waited.has(s))) waited.add(segment); },
      onCodePathSegmentEnd(segment) { open.delete(segment); },
      onCodePathSegmentLoop(from, to) { if (waited.has(from)) waited.add(to); },
      "AwaitExpression:exit"() { for (const segment of open) waited.add(segment); },
      "CallExpression[callee.type='Identifier']:exit"({ callee }) {
        if (![...open].some((segment) => waited.has(segment))) return;
        if (callee.name === "navigateTo") gone(callee);
        else if (madeBy(callee) === "useLead") context.report({ node: callee, messageId: "late", data: { name: callee.name } });
      },
    };
    const services = context.sourceCode.parserServices;
    if (!services?.defineTemplateBodyVisitor) return script;   // a template's code is read by no ways: what waits there leads nowhere
    return services.defineTemplateBodyVisitor({ "VExpressionContainer:has(AwaitExpression, MemberExpression[property.name='then']) CallExpression[callee.name='navigateTo']": gone }, script);
  },
};

export const plugin = { meta: { name: "debussy" }, rules: { "layer-boundary": layerBoundary, "layer-calls": layerCalls, "plain-export": plainExport, "one-composer": oneComposer, "select-model": selectModel, "session-link": sessionLink, "time-zone": timeZone, "director-predicate": directorPredicate, "one-read": oneRead, "one-toast": oneToast, "narrow-interface": narrowInterface, "u-named-whole": uNamedWhole, "scroll-at-once": scrollAtOnce, "lead-who-stayed": leadWhoStayed } };
