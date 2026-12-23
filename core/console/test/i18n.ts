// The real vue-i18n, with every layer's messages and the console's plural rules, set to `fr`. A key missing from the catalogues fails the test that
// asked for it: a test never draws a key in silence.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { toRaw } from "vue";
import { createI18n } from "vue-i18n";
import type { Tongue } from "../app/utils/format.ts";
import { pluralRules, type Language } from "../app/utils/locale.ts";
import { quickly } from "../app/utils/said.ts";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const dirs = (parent: string, ...below: string[]) => existsSync(parent) ? readdirSync(parent).map((d) => resolve(parent, d)).filter((d) => statSync(d).isDirectory()).map((d) => resolve(d, ...below)) : [];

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

// Its `t` is the one the app gives it (app/plugins/language.ts); vue-i18n's own is kept for the test that holds the one to the other.
const said = i18n.global as unknown as { t: Parameters<typeof quickly>[0]; locale: { value: Language }; messages: { value: Record<Language, object> } };
export const composed = said.t;
said.t = quickly(composed, () => said.locale.value, () => toRaw(said.messages.value)[said.locale.value], pluralRules);

// `useI18n()` in a component with no messages of its own warns that it falls back to the global scope, in every build but production: what every
// presenter does.
const warn = console.warn;
console.warn = (...args: unknown[]) => { if (!String(args[0]).includes("Not found parent scope")) warn(...args); };

/* A test that failed on a key has said so already. */
export function forgetMissingKeys() { missing.length = 0; }

export function assertNoMissingKey() {
  if (!missing.length) return;
  const keys = [...new Set(missing)];
  missing.length = 0;
  throw new Error(`i18n key(s) missing from the catalogues: ${keys.join(", ")}`);
}

export async function inLanguage<T>(language: Language, fn: () => T | Promise<T>): Promise<T> {
  i18n.global.locale.value = language;
  try { return await fn(); } finally { i18n.global.locale.value = "fr"; }
}

export function tongueOf(language: Language): Tongue {
  // eslint-disable-next-line @intlify/vue-i18n/no-dynamic-keys -- the harness says any key of the catalogue
  const say: Tongue["t"] = (key, params) => i18n.global.t(key, params ?? {}, { locale: language });
  return { language, t: say, label: say };
}
