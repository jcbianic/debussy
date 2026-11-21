// The languages of the console and their plural rules (ADR 0080). Pure: the module's config (i18n/i18n.config.ts) and the test harness
// (test/i18n.ts) both read it, so a test counts as the console does.
export const LANGUAGES = ["fr", "en"] as const;
export type Language = (typeof LANGUAGES)[number];
export const DEFAULT_LANGUAGE: Language = "fr";

const known = (language: unknown): language is Language => LANGUAGES.includes(language as Language);

/** The cookie that keeps a reader's language, named after the instance as the door's is after its key: a browser does not tell two
 * instances on one machine apart (ADR 0073). */
export const languageCookie = (instance: string): string => `debussy-lang-${instance}`;

/** The reader's language: their cookie's, else the instance's (`[instance] language`), else French. A word that is no language counts
 * for nothing: a stale cookie never breaks the page. */
export const languageOf = (cookie: unknown, instance: unknown): Language =>
  known(cookie) ? cookie : known(instance) ? instance : DEFAULT_LANGUAGE;

/** vue-i18n applies the English rule to every language that gives none ("0 attentes"); French has 0 and 1 in the singular. A message
 * has two forms ("one | many"), or three ("zero | one | many"). */
export const pluralRules: Record<string, (choice: number, choicesLength: number) => number> = {
  fr: (choice, choicesLength) => {
    const one = new Intl.PluralRules("fr").select(choice) === "one";
    return choicesLength === 3 ? (choice === 0 ? 0 : one ? 1 : 2) : one ? 0 : 1;
  },
};
