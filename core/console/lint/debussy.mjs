// The console's architecture rules, held by ESLint (eslint.config.mjs):
//   - a component presents: it neither reads, reads again, acts nor navigates (the page orchestrates), but a region (`<Name>Region.vue`,
//     ADR 0104 D3), which acts through its layer's composables (`use<Brick><Name>`): it reaches the gateway by none else, and binds no key;
//   - the shell (app/) names no brick, except the layout, the front's composition root;
//   - a layer (layers/<brick>/) imports nothing from another layer, the shell nothing from a layer;
//   - a layer names nothing of another layer that its `interface.json` does not list (a util, a composable, a component: a call, a reference or
//     a tag): Nuxt auto-imports them into every layer, so they would pass the rule above without an `import`; the owner of a name is read in
//     Nuxt's maps (lint/nuxt-maps.mjs), never guessed from its prefix;
//   - a component takes 20 entries at most (`debussy/narrow-interface`, ADR 0104): its props, each `defineModel` and each event, a region as a presenter;
//     a wider one is a debt listed in WIDE with its exact count, which only shrinks;
//   - a brick's page draws itself in <AppPage> (header, content, rail as slots): the shell holds its width, its header, its rail;
//   - the look lives in app/assets/css/: neither <style> nor utility class in a .vue;
//   - a session's page is built in one place, `sessionPath(session)`: its link follows its id, never its name, which archiving frees;
//   - no text written in a template: it is a message of the catalogues (ADR 0082), everywhere;
//   - a layer's messages are its own: a key of another layer's is refused as its composable is (layer-calls);
//   - only utils/format.ts reads a time zone (`debussy/time-zone`): the rest formats through `useFormat()`;
//   - a Director is recognised by `isDirectorKey`, never by an equality on an actor, a sender or a requester (`debussy/director-predicate`, ADR 0102);
//   - text is written in one field, `<BaseComposer>` (`debussy/one-composer`): no `<textarea>` nor `<UTextarea>` elsewhere, but a file edited as such, marked `data-editor`;
//   - the keyboard is one keymap, bound by the layout (ADR 0031): a brick declares its commands (its page's meta and useCommands, NavItem.keys), it binds none.
// The bricks are read from layers/: a new layer is covered without touching this file.
import { readdirSync } from "node:fs";
import { dirname, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { compileScript, parse } from "vue/compiler-sfc";
import { declaredInterface, owners, shellInterface } from "./nuxt-maps.mjs";

export const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");

/** What a template says that is text: its content, and the attributes that carry some. Punctuation, figures and symbols alone are not text. */
export const RAW_TEXT = {
  attributes: { "/.+/": ["title", "aria-label", "aria-placeholder", "aria-roledescription", "aria-valuetext", "label", "placeholder", "description", "alt"] },
  ignorePattern: "^[\\s\\d\\p{P}\\p{S}]*$",
};
/** The bricks: a folder per layer in layers/. */
export const BRICKS = readdirSync(resolve(ROOT, "layers"), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name);
const Cap = (s) => s[0].toUpperCase() + s.slice(1);

/** The calls that have an effect: read the gateway, read again, act, navigate. */
export const EFFECTS = ["$fetch", "useRequestFetch", "useGateway", "useFetch", "useLazyFetch", "useAsyncData", "useLazyAsyncData", "useRead", "useNuxtData", "refreshNuxtData", "clearNuxtData",
  "navigateTo", "useRouter", "usePolling", "useAct"];
const BRICK_CALL = `CallExpression[callee.name=/^use(${BRICKS.map(Cap).join("|")})/]`;
const EFFECT_CALL = `CallExpression[callee.name=/^(${EFFECTS.map((e) => e.replace("$", "\\$")).join("|")})$/]`;

const PRESENT = "a component presents: props in, events out; the page orchestrates (reads, acts, navigation)";
const SHELL = "the shell names no brick: only app/layouts/default.vue composes their entries";

/** The keyboard is one keymap, which the layout binds (ADR 0031): a brick declares its commands, it binds no key of its own. */
export const keymapSyntax = [{ selector: "CallExpression[callee.name='defineShortcuts']",
  message: "the keyboard is one keymap, bound by the layout (ADR 0031): declare a command (definePageMeta({ commands }) and useCommands, or NavItem.keys), bind no key" }];

/** A fold's name is a literal (ADR 0086): an extension that observes the console reads the names from its sources, and `:name` has none to read. */
export const foldSyntax = [{ selector: "VElement[rawName='BaseFold'] > VStartTag > VAttribute[directive=true][key.name.name='bind'][key.argument.name='name']",
  message: "a fold's name is a literal (ADR 0086): write name=\"<layer>-<place>-<what>\", never :name" }];

// A presenter drawn by the server and hydrated by the browser reads the time it is given: the clock moves between the two.
const CLOCK = "a component draws the page's time from the page's clock: take it as a prop, best the getter `clock` (the page's `() => now.value`, of useNow) read in computeds, so a tick that changes no word draws nothing; never `Date.now()`, which moves between the server's render and the browser's";
export const presenterSyntax = [
  ...foldSyntax,
  { selector: EFFECT_CALL, message: PRESENT },
  { selector: "CallExpression[callee.object.name='Date'][callee.property.name='now']", message: CLOCK },
  { selector: BRICK_CALL, message: PRESENT },
  ...keymapSyntax,
];
/** A region (ADR 0104 D3) acts through its layer's composables: it may call them (`layer-calls` keeps it to its own layer), never the gateway, a read or a navigation itself, and binds no key. */
export const regionSyntax = [
  ...foldSyntax,
  { selector: EFFECT_CALL, message: "a region acts through its layer's composables (use<Brick><Name>), never the gateway, a read or a navigation itself" },
  ...keymapSyntax,
];
export const shellSyntax = [{ selector: BRICK_CALL, message: SHELL }, ...foldSyntax];

const FRAME = "a page draws itself in <AppPage>: title, meta, actions, content and rail as slots; the shell holds its width, its header and its rail";
export const pageSyntax = [
  ...foldSyntax,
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

// What this rule holds is what D11 words: the auto-imports of another layer, called, referred to or drawn (its lazy twin too). It does not see an explicit `import`, from a path (`layer-boundary`) or from `#components` / `#imports`, nor
// `resolveComponent("…")`, nor a function kept in a variable: they are not auto-imports.
/** The calls that take a message key: `t`, `$t` (a template's), and the marker `tk`. */
const MESSAGE_CALLS = ["t", "$t", "tk"];

const layerCalls = {
  meta: { type: "problem", docs: { description: "a layer names nothing of another layer that the other's interface.json does not list" },
    // `interfaces`: a layer's list instead of its interface.json (lint/interface.test.mjs measures with none, to find what is in use).
    // `extension`: the rule of an extension's repository (ADR 0104 D1): the console's names come from the .nuxt/ of the application that lints, and an
    // extension's layer takes of them only app/interface.json, and nothing of a brick's layer.
    schema: [{ type: "object", properties: { interfaces: { type: "object" }, extension: { type: "boolean" } }, additionalProperties: false }],
    messages: { offered: "an extension's layer names nothing of the console's but what it offers: « {{name}} » is the {{to}}'s and is not in `app/interface.json` (a brick's layer offers nothing to an extension)",
                name: "a layer names nothing of another layer's but its interface: « {{name}} » is the layer « {{to}} »'s and `layers/{{to}}/interface.json` does not list it; Nuxt auto-imports it without an `import`; share it as a base/ name, or go through the gateway, or list it there if it must be shared",
                component: "a layer draws no component of another layer's but its interface: « <{{name}}> » is the layer « {{to}} »'s and `layers/{{to}}/interface.json` does not list it; Nuxt auto-imports it without an `import`; share it as a base/ component (props in, events out), or list it there",
                key: "a layer uses no message of another layer: « {{name}} » is the layer « {{to}} »'s; a layer's messages are its own (under its prefix), or the shell's (`shell.`)" } },
  create(context) {
    const extension = context.options[0]?.extension === true;
    const mine = extension ? null : owner(context.filename);   // the config scopes this rule to layers/
    const others = BRICKS.filter((b) => b !== mine);
    const listed = (layer) => context.options[0]?.interfaces?.[layer] ?? declaredInterface(layer);
    const offered = extension ? shellInterface() : [];
    const { values, components } = owners(extension ? resolve(context.cwd, ".nuxt") : undefined);
    // A name that Nuxt auto-imports from another layer's files, and that this layer's interface does not list.
    const unlisted = (name, map) => {
      const to = map.get(name);
      if (extension) return to && !(to === "shell" && offered.includes(name)) ? to : null;
      return to && to !== "shell" && to !== mine && !listed(to).includes(name) ? to : null;
    };
    const value = (node, name) => {
      const to = unlisted(name, values);
      if (to) context.report({ node, messageId: extension ? "offered" : "name", data: { name, to } });
    };
    const foreign = (node, key) => {   // a message key is `<layer>.…`: only the layer's own, or the shell's
      const to = others.find((b) => key.startsWith(`${b}.`));
      if (to) context.report({ node, messageId: "key", data: { name: key, to } });
    };
    const script = {
      "Program:exit"() {   // every name the script uses and declares nowhere (a call, or a reference): left unresolved, or resolved to a global that Nuxt's config declares for its auto-imports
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
    // A template's name that no `v-for` nor slot declares may be the script's: a prop, or a binding of `<script setup>` (`label`, `icon`), which is the layer's own.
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

/** The entries a component may have: props, each `defineModel` and each event. */
export const NARROW = 20;

/** The components over NARROW, each with its exact count (by Nuxt's name): a debt, which only shrinks. A count that grows fails, and so does one that
 * falls (lower it here), and one back under NARROW (remove it). */
export const WIDE = {
  BaseCardTile: 21, BaseColumns: 23,
  AgentRail: 24,
  BoardAgentPanel: 23, BoardSteward: 31, BoardStewardsPanel: 23,
  CardArtifactPage: 32, CardDashboard: 60, CardRail: 31, CardTalk: 27,
};

/** Why each debt of WIDE is there (a name per entry, the same keys): the rule that holds a list of exceptions says it (AGENTS.md). The first eight are the ones ADR 0104 D4
 * counted when it set the bound (their counts have fallen since); the three marked « measured » were over it too when `narrow-interface` first ran, and ADR 0104 does not name them. */
export const WHY = {
  BaseCardTile: "measured, not named by ADR 0104 D4: 21 entries when `narrow-interface` first ran; cut it where it does two things, or lower the count",
  BaseColumns: "measured, not named by ADR 0104 D4: 22 entries when `narrow-interface` first ran, 23 with `owed` (card 475), `board` out and `lanes` in (card 597); cut it where it does two things, or lower the count",
  AgentRail: "ADR 0104 D4 (the agent's Rail, 24): a region per fold of the agent's rail cuts it",
  BoardAgentPanel: "measured, not named by ADR 0104 D4: 23 entries when `narrow-interface` first ran; cut it where it does two things, or lower the count",
  BoardSteward: "ADR 0104 D4 (Steward, 27, now 31 with the evolution mode and the prefill): cut where the panel's head, side and conversation are separate presenters",
  BoardStewardsPanel: "ADR 0104 D4 (StewardsPanel, 32, now 23, 25 before card 470 gave the routines a panel of their own): cut by a region of the activity",
  CardArtifactPage: "ADR 0104 D4 (ArtifactPage, 46, now 42 with CardFeedbackRegion, card 349, now 32 with CardServerRegion, card 500): cut by a region per form of artifact",
  CardDashboard: "ADR 0104 D4 (Dashboard, 94, now 60 with CardVerdictRegion, card 560): each region of T8-T10 lowers it",
  CardRail: "ADR 0104 D4 (Rail, 39, 35 with CardFeedbackRegion, card 349, now 31 with its feedback fold a slot of the page, card 415): cut by a region per fold",
  CardTalk: "ADR 0104 D4 (Talk, 25, now 27 with the joined conversation's passage): kept until `CardTalkRegion` takes the tab's acts (T6)",
};

/** A component's name as Nuxt registers it: `layers/card/app/components/card/Rail.vue` is `CardRail`, `session/SessionLink.vue` is `SessionLink`. */
function componentName(file) {
  const parts = relative(ROOT, file).split(sep);
  const name = parts.at(-1).replace(/\.vue$/, "");
  const dir = parts.at(-2);
  const prefix = pascal(dir);
  return parts.includes("components") && dir !== "components" && !name.startsWith(prefix) ? prefix + name : name;
}

/** The members a props or emits declaration lists (a type literal, an array or an object), or null when it is not written in place. */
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

/** The one file that tells a Director's key from another (ADR 0102): the rest asks `isDirectorKey`. */
export const DIRECTOR_HOME = "app/utils/role.ts";

// A Director is anonymous (`director`) or named (`director:alice`): the key of who acted, sent or asked (`actor`, `sender`, `requester`)
// is never compared with `"director"`, which stays true for the first and false for the second. What it does not see: a key held in a
// variable of another name, which the review holds.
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

/** The one file that calls Nuxt's reads: every other read of the console goes through `useRead` (or `usePolledRead`, which uses it). */
export const READ_HOME = "app/composables/useRead.ts";

// Nuxt reads a key again on the server each time a component asks for it: the layout's header drawn with one answer, the page's later
// read writing another into the payload, the browser hydrates onto other text. `useRead` reads a key once per request; a bare
// `useAsyncData` or `useFetch` would not.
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

/** The one file that draws a text area: the common field. */
export const COMPOSER_HOME = "app/components/base/Composer.vue";

// A text the Director writes goes through `<BaseComposer>` (mentions, keys, files, one look). An element marked `data-editor` is the exception:
// a file edited as such (a TOML definition, a SKILL.md, an agent's document, a description). The mark is the declaration; the review weighs it.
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

export const plugin = { meta: { name: "debussy" }, rules: { "layer-boundary": layerBoundary, "layer-calls": layerCalls, "one-composer": oneComposer, "session-link": sessionLink, "time-zone": timeZone, "director-predicate": directorPredicate, "one-read": oneRead, "narrow-interface": narrowInterface, "u-named-whole": uNamedWhole } };
