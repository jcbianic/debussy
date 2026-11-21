// The catalogues of the console (ADR 0082): where they are, what they hold, which keys the code uses, and what is wrong with them.
// The ESLint plugin's `no-missing-keys` and `no-unused-keys` read `t`, `$t` and `keypath` in .js and .vue files under the console's
// folder: not `tk`, not a .ts, not an extension's layer, which lives outside it. This does, and replaces them (lint/catalogues.test.mjs).
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { basename, relative, resolve, sep } from "node:path";
import { ROOT } from "./debussy.mjs";

const EXTENSIONS = resolve(ROOT, "../../extensions");
const dirs = (parent) => (existsSync(parent) ? readdirSync(parent).map((d) => resolve(parent, d)).filter((d) => statSync(d).isDirectory()) : []);

/** The layers that carry a catalogue: the shell, a brick, an extension (its prefix is its name) and the probe. `dir` holds its sources. */
export function layers() {
  return [
    { prefix: "shell", dir: resolve(ROOT, "app") },
    ...dirs(resolve(ROOT, "layers")).map((d) => ({ prefix: basename(d), dir: d })),
    ...dirs(EXTENSIONS).flatMap((x) => dirs(x).filter((d) => /^debussy_\w+$/.test(basename(d))).map((d) => ({ prefix: basename(x), dir: resolve(d, "console") }))),
    { prefix: "probe", dir: resolve(ROOT, "e2e/probe/debussy_probe/console") },
  ];
}

/** `{ shell: { ask: { optional: "…" } } }` as pairs `["shell.ask.optional", "…"]`. */
export function flatten(messages, prefix = "") {
  return Object.entries(messages).flatMap(([key, value]) => (typeof value === "string" ? [[`${prefix}${key}`, value]] : flatten(value, `${prefix}${key}.`)));
}

/** The catalogue of a layer in a language: its messages by key. The shell's catalogue is `i18n/locales/` at the root of the console. */
export function catalogue(layer, language) {
  const file = resolve(layer.prefix === "shell" ? ROOT : layer.dir, "i18n/locales", `${language}.json`);
  return existsSync(file) ? Object.fromEntries(flatten(JSON.parse(readFileSync(file, "utf8")))) : {};
}

/** Every source of the console and of its layers that can name a key: .vue and .ts, not the tests, not what is generated. */
export function sources() {
  const found = [];
  const walk = (dir) => {
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      const path = resolve(dir, entry.name);
      if (entry.isDirectory()) { if (!["node_modules", ".nuxt", ".output", "i18n"].includes(entry.name)) walk(path); }
      else if (/\.(vue|ts)$/.test(entry.name) && !/\.test\.ts$/.test(entry.name)) found.push({ file: relative(ROOT, path).split(sep).join("/"), text: readFileSync(path, "utf8") });
    }
  };
  for (const layer of layers()) if (existsSync(layer.dir)) walk(layer.dir);
  return found;
}

const KEY = "[a-z][\\w]*(?:\\.[\\w]+)+";
const CALL = new RegExp(`(?<![\\w.$])(?:\\$t|t|tk)\\(\\s*(["'\`])(${KEY})\\1`, "g");
const KEYPATH = new RegExp(`\\bkeypath=(["'])(${KEY})\\1`, "g");

/** The keys a source names by a literal: `t("…")`, `$t("…")`, `tk("…")` and `keypath="…"`. */
export function usedKeys(text) {
  return [...text.matchAll(CALL), ...text.matchAll(KEYPATH)].map((m) => m[2]);
}

/**
 * What is wrong with the catalogues, as sentences: `catalogues` is `[{ prefix, fr, en }]` (the messages by key), `files` the sources
 * `[{ file, text }]`. A key carries its layer's prefix; `fr` and `en` have the same keys; every key is used; every key used exists.
 */
export function problems(catalogues, files) {
  const out = [];
  for (const { prefix, fr, en } of catalogues) {
    for (const language of ["fr", "en"]) {
      for (const key of Object.keys({ fr, en }[language])) {
        if (!key.startsWith(`${prefix}.`)) out.push(`« ${key} » (${language}) does not start with its layer's prefix « ${prefix}. »: layers' catalogues are merged, and a key without its prefix would overwrite another's in silence`);
      }
    }
    for (const key of Object.keys(fr)) if (!(key in en)) out.push(`« ${key} » is in fr and missing in en`);
    for (const key of Object.keys(en)) if (!(key in fr)) out.push(`« ${key} » is in en and missing in fr (French is the reference)`);
  }
  const known = new Set(catalogues.flatMap((c) => Object.keys(c.fr)));
  const used = new Map();
  for (const { file, text } of files) for (const key of usedKeys(text)) used.set(key, [...(used.get(key) ?? []), file]);
  for (const key of known) if (!used.has(key)) out.push(`« ${key} » is never used: a message nobody asks for is removed`);
  for (const [key, where] of used) if (!known.has(key)) out.push(`« ${key} » is used (${[...new Set(where)].join(", ")}) and is in no catalogue`);
  return out;
}

/** The real catalogues and the real sources. */
export const everything = () => ({ catalogues: layers().map((l) => ({ prefix: l.prefix, fr: catalogue(l, "fr"), en: catalogue(l, "en") })), files: sources() });
