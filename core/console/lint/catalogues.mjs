// The console's catalogues: where they are, what they hold, which keys the code uses. Replaces the ESLint plugin's `no-missing-keys` and
// `no-unused-keys`, which read only `t`, `$t` and `keypath` in .js and .vue under the console's folder, not `tk`, a .ts or an extension's layer (ADR
// 0082).
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { basename, relative, resolve, sep } from "node:path";
import { ROOT } from "./debussy.mjs";

const EXTENSIONS = resolve(ROOT, "../../extensions");
const dirs = (parent) => (existsSync(parent) ? readdirSync(parent).map((d) => resolve(parent, d)).filter((d) => statSync(d).isDirectory()) : []);

/* The shell, a brick, an extension (its prefix is its name) and the probe. */
export function layers() {
  return [
    { prefix: "shell", dir: resolve(ROOT, "app") },
    ...dirs(resolve(ROOT, "layers")).map((d) => ({ prefix: basename(d), dir: d })),
    ...dirs(EXTENSIONS).flatMap((x) => dirs(x).filter((d) => /^debussy_\w+$/.test(basename(d))).map((d) => ({ prefix: basename(x), dir: resolve(d, "console") }))),
    { prefix: "probe", dir: resolve(ROOT, "e2e/probe/debussy_probe/console") },
  ];
}

export function flatten(messages, prefix = "") {
  return Object.entries(messages).flatMap(([key, value]) => (typeof value === "string" ? [[`${prefix}${key}`, value]] : flatten(value, `${prefix}${key}.`)));
}

/* The shell's catalogue is `i18n/locales/` at the root of the console. */
export function catalogue(layer, language) {
  const file = resolve(layer.prefix === "shell" ? ROOT : layer.dir, "i18n/locales", `${language}.json`);
  return existsSync(file) ? Object.fromEntries(flatten(JSON.parse(readFileSync(file, "utf8")))) : {};
}

/* Not the tests, not what is generated. */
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

export function usedKeys(text) {
  return [...text.matchAll(CALL), ...text.matchAll(KEYPATH)].map((m) => m[2]);
}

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

// The registers and the plurals of the console's two languages (ADR 0082, D10). `TO_AN_AGENT`: what the Director says to an agent, whom one says « tu ».
export const TO_AN_AGENT = ["card.author.message"];
const TU = /(?<![\p{L}\p{N}_])(?:(?:tu|toi|ta|ton|tes|te)(?![\p{L}\p{N}_])|t['’](?=\p{L}))/iu;
const FRENCH = /(?<![\p{L}\p{N}_])(?:re)?(?:déposer|vous|votre|vos|pour|avec|dans|une|les|aucune?)(?![\p{L}\p{N}_])/iu;

/* vue-i18n's own test of a message (`detectHtmlTag`): under `nuxt dev` one that matches fails its whole catalogue, and the browser shows the keys. */
const TAG = /<\/?[\w\s="/.':;#-/]+>/;

/* No message holds what reads as an HTML tag. French says « vous » to the Director; English holds no French; neither writes « (s) », and an English singular in « s » whose plural has none is reversed. */
export function wording(catalogues) {
  const out = [];
  for (const { fr, en } of catalogues) {
    for (const [key, said] of Object.entries(fr)) if (TU.test(said) && !TO_AN_AGENT.includes(key)) out.push(`« ${key} » (fr) says « tu » to the Director: the console says « vous » (${said})`);
    for (const [language, messages] of Object.entries({ fr, en })) {
      for (const [key, said] of Object.entries(messages)) if (TAG.test(said)) out.push(`« ${key} » (${language}) holds « ${TAG.exec(said)[0]} », which vue-i18n takes for HTML: under nuxt dev the catalogue does not load`);
      for (const [key, said] of Object.entries(messages)) if (said.includes("(s)")) out.push(`« ${key} » (${language}) writes « (s) »: give its two forms, « {n} mission | {n} missions »`);
    }
    for (const [key, said] of Object.entries(en)) {
      if (FRENCH.test(said)) out.push(`« ${key} » (en) holds French: ${said}`);
      const [one, other] = said.split("|").slice(-2).map((form) => form.trim());
      if (other !== undefined && one.endsWith("s") && !other.endsWith("s")) out.push(`« ${key} » (en) has its plural reversed: the form for one comes first (${said})`);
    }
  }
  return out;
}

export const everything = () => ({ catalogues: layers().map((l) => ({ prefix: l.prefix, fr: catalogue(l, "fr"), en: catalogue(l, "en") })), files: sources() });
