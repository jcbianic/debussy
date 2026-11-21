// The reader's language, chosen in the panel Apparence (ADR 0082): the cookie `debussy-lang-<id>` remembers it for a year, as usePref does
// (named after the instance, which the language plugin learned from GET /director), and `setLocale` changes the page without reloading it.
import type { Schemas } from "~/utils/gateway.gen";
import { tk } from "../utils/i18n";
import { LANGUAGES, languageCookie, type Language } from "../utils/locale";

const A_YEAR = 60 * 60 * 24 * 365;
/** Each language in its own name, whatever the reader's: both catalogues say the same. */
const NAMES = { fr: tk("shell.appearance.languages.fr"), en: tk("shell.appearance.languages.en") } as const;

export function useLanguage() {
  const { locale, setLocale } = useI18n();
  const label = useLabel();
  const known = useState<Schemas["Director"] | null>("director", () => null);
  // Without the instance's id (the gateway did not answer) the cookie has no name: the page still changes, and is not remembered.
  const cookie = known.value?.instance ? useCookie<string | null>(languageCookie(known.value.instance), { default: () => null, maxAge: A_YEAR, sameSite: "lax", path: "/" }) : null;
  const language = computed<Language>({
    get: () => (locale.value === "en" ? "en" : "fr"),
    set: (next) => { void setLocale(next); if (cookie) cookie.value = next; },
  });
  const languages = computed(() => LANGUAGES.map((id) => ({ id, label: label(NAMES[id]) })));
  return { language, languages };
}
