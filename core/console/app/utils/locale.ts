// The languages of the console and their plural rules (ADR 0082). Pure: the module's config (i18n/i18n.config.ts) and the test harness
// (test/i18n.ts) both read it, so a test counts as the console does.
export const LANGUAGES = ["fr", "en"] as const;
export type Language = (typeof LANGUAGES)[number];
export const DEFAULT_LANGUAGE: Language = "fr";

const known = (language: unknown): language is Language => LANGUAGES.includes(language as Language);

/** The cookie that keeps a reader's language, named after the instance as the door's is after its key: a browser does not tell two
 * instances on one machine apart (ADR 0082). */
export const languageCookie = (instance: string): string => `debussy-lang-${instance}`;

/** The pages before the badge, where no one has chosen a language yet: there alone the browser's is listened to (ADR 0082, D3 amended). */
export const atTheDoor = (path: string): boolean => path === "/login" || path === "/welcome";

/** The first language of the console among those a browser asks for, `Accept-Language` as sent or `navigator.languages` joined; "" when it asks for none of them. */
export function browserLanguage(asked: string | undefined): Language | "" {
  const wanted = (asked ?? "").split(",").map((part) => {
    const [tag, ...rest] = part.trim().toLowerCase().split(";");
    const q = rest.map((r) => r.trim()).find((r) => r.startsWith("q="));
    return { language: tag!.split("-")[0], q: q ? Number(q.slice(2)) || 0 : 1 };
  });
  return wanted.filter((w) => w.q > 0).sort((a, b) => b.q - a.q).map((w) => w.language).find(known) ?? "";
}

/** The reader's language: their cookie's, else the browser's (`browser`: given at the door alone), else the instance's (`[instance] language`),
 * else French. A word that is no language counts for nothing: a stale cookie never breaks the page. */
export const languageOf = (cookie: unknown, instance: unknown, browser: unknown = ""): Language =>
  [cookie, browser, instance].find(known) ?? DEFAULT_LANGUAGE;

const FRENCH = new Intl.PluralRules("fr");   // made once: making one costs three times what the rest of a counted text does

export const pluralRules: Record<string, (choice: number, choicesLength: number) => number> = {
  fr: (choice, choicesLength) => {
    const one = FRENCH.select(choice) === "one";
    return choicesLength === 3 ? (choice === 0 ? 0 : one ? 1 : 2) : one ? 0 : 1;
  },
  // vue-i18n's own, for whoever counts without it (said.ts).
  en: (choice, choicesLength) => (choicesLength === 2 ? (choice && choice <= 1 ? 0 : 1) : Math.min(choice, 2)),
};
