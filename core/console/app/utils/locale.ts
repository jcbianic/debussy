// The languages of the console and their plural rules (ADR 0080). Pure: the module's config (i18n/i18n.config.ts) and the test harness
// (test/i18n.ts) both read it, so a test counts as the console does.
export const LANGUAGES = ["fr", "en"] as const;
export type Language = (typeof LANGUAGES)[number];
export const DEFAULT_LANGUAGE: Language = "fr";

/** vue-i18n applies the English rule to every language that gives none ("0 attentes"); French has 0 and 1 in the singular. A message
 * has two forms ("one | many"), or three ("zero | one | many"). */
export const pluralRules: Record<string, (choice: number, choicesLength: number) => number> = {
  fr: (choice, choicesLength) => {
    const one = new Intl.PluralRules("fr").select(choice) === "one";
    return choicesLength === 3 ? (choice === 0 ? 0 : one ? 1 : 2) : one ? 0 : 1;
  },
};
