// vue-i18n in the tests: the real one, with the messages of every layer (the shell, the bricks, the extensions, the probe) and the
// plural rules of the console, set to `fr`. `mount` and `mountComposable` install it, so a presenter and a composable read their
// text through `$t`, `useI18n` and `<i18n-t>` as in Nuxt. A key missing from the catalogues fails the test that asked for it: a test
// never draws a key in silence. `inLanguage("en", fn)` is for the rare test in English.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { createI18n } from "vue-i18n";
import { speakFrenchWith, type Tongue } from "../app/utils/format.ts";
import { pluralRules, type Language } from "../app/utils/locale.ts";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const dirs = (parent: string, ...below: string[]) => existsSync(parent) ? readdirSync(parent).map((d) => resolve(parent, d)).filter((d) => statSync(d).isDirectory()).map((d) => resolve(d, ...below)) : [];

/** The `i18n/locales` of each layer: the shell's, the bricks', the extensions' (`extensions/<x>/debussy_<x>/console`) and the probe's. */
export const CATALOGUES = [
  resolve(ROOT, "i18n/locales"),
  ...dirs(resolve(ROOT, "layers"), "i18n/locales"),
  ...dirs(resolve(ROOT, "../../extensions")).flatMap((x) => dirs(x).filter((d) => /\/debussy_\w+$/.test(d)).map((d) => resolve(d, "console/i18n/locales"))),
  resolve(ROOT, "e2e/probe/debussy_probe/console/i18n/locales"),
].filter(existsSync);

type Messages = { [key: string]: string | Messages };
const merge = (into: Messages, from: Messages) => {
  for (const [key, value] of Object.entries(from)) {
    const here = into[key];
    into[key] = typeof value === "object" && typeof here === "object" ? merge(here, value) : value;
  }
  return into;
};
const messages = (language: Language) => CATALOGUES.reduce<Messages>((all, dir) => {
  const file = resolve(dir, `${language}.json`);
  return existsSync(file) ? merge(all, JSON.parse(readFileSync(file, "utf8"))) : all;
}, {});

/** The keys asked for and absent, since the last `assertNoMissingKey()`. */
const missing: string[] = [];

export const i18n = createI18n({
  legacy: false,
  locale: "fr",
  fallbackLocale: false,
  messages: { fr: messages("fr"), en: messages("en") },
  pluralRules,
  missingWarn: false,
  fallbackWarn: false,
  // Vue catches what a render throws and logs it: the key is noted too, and the harness raises it once the render is done.
  missing: (locale, key) => { missing.push(`${key} (${locale})`); throw new Error(`i18n key(s) missing from the catalogues: ${key} (${locale})`); },
});

// `useI18n()` in a component with no messages of its own says it falls back to the global scope, in every build but production: what
// every presenter does (in the browser, the production build, nothing is said).
const warn = console.warn;
console.warn = (...args: unknown[]) => { if (!String(args[0]).includes("Not found parent scope")) warn(...args); };

/** Forgets the keys noted so far: a test that failed on one has said so already. Called by `mount` and `mountComposable` before they render. */
export function forgetMissingKeys() { missing.length = 0; }

/** Throws if a key was asked for and is not in the catalogues. Called by `mount` and `mountComposable` once they have rendered. */
export function assertNoMissingKey() {
  if (!missing.length) return;
  const keys = [...new Set(missing)];
  missing.length = 0;
  throw new Error(`i18n key(s) missing from the catalogues: ${keys.join(", ")}`);
}

/** Runs `fn` with the console in `language`, then puts `fr` back. */
export async function inLanguage<T>(language: Language, fn: () => T | Promise<T>): Promise<T> {
  i18n.global.locale.value = language;
  try { return await fn(); } finally { i18n.global.locale.value = "fr"; }
}

/** The tongue the pure utils take (utils/format.ts), saying the catalogues' messages in `language`. */
export function tongueOf(language: Language): Tongue {
  // eslint-disable-next-line @intlify/vue-i18n/no-dynamic-keys -- the harness says any key of the catalogue
  const say: Tongue["t"] = (key, params) => i18n.global.t(key, params ?? {}, { locale: language });
  return { language, t: say, label: say, has: (key) => i18n.global.te(key, language) };
}

// What the utils' French default (FRENCH) says in every test: the catalogues of every layer, in French, like the browser's (`provideFrench`).
// eslint-disable-next-line @intlify/vue-i18n/no-dynamic-keys -- any key of the catalogues, like `tongueOf`
speakFrenchWith((key, params) => i18n.global.t(key, params ?? {}, { locale: "fr" }));
