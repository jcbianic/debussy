// The language of the page, before anything draws (ADR 0073). The console learns the instance's id and language from the gateway's open
// route, GET /director: the id, to name the reader's cookie (`debussy-lang-<id>`, one per instance on a machine); the language, for a
// browser that has no cookie. The answer is kept in `useState`, which the door's middleware reads instead of asking again, and which the
// browser hydrates from the server's page. The language itself is decided once, on the server, and kept in `useState("language")` too: the
// browser takes it from the payload and never reads the cookie again while it hydrates (a cookie written meanwhile, by another tab or a
// slow catalogue's delay, would make the browser pick another language than the server drew: a hydration mismatch). A gateway that does not answer, or
// an instance that says none: French. The console never writes the instance's language.
import type { Schemas } from "~/utils/gateway.gen";
import { languageCookie, languageOf } from "~/utils/locale";

export default defineNuxtPlugin({
  name: "debussy:language",
  dependsOn: ["i18n:plugin"],
  async setup(nuxtApp) {
    const known = useState<Schemas["Director"] | null>("director", () => null);
    if (import.meta.server) known.value = await useRequestFetch()<Schemas["Director"]>("/api/director").catch(() => null);
    const language = useState<string>("language", () => "");
    if (import.meta.server) {
      const cookie = known.value?.instance ? useCookie<string | null>(languageCookie(known.value.instance)).value : null;
      language.value = languageOf(cookie, known.value?.language);
    }
    // The utils that still default to French (until the bricks are migrated) read the console's French messages, loaded whatever the language.
    await (nuxtApp.$i18n as { loadLocaleMessages(language: string): Promise<void> }).loadLocaleMessages("fr");
    provideFrench(nuxtApp.$i18n as never);
    await (nuxtApp.$i18n as { setLocale(language: string): Promise<void> }).setLocale(language.value);
  },
});
