// The language of the page, before anything draws (ADR 0082). The gateway's open route, GET /director, gives the id, to name the reader's cookie (`debussy-lang-<id>`, one per instance on a machine),
// and the language, for a browser that has no cookie. The answer is kept in `useState`, so that the door's middleware does not ask again
// and the browser hydrates from the server's page. The language is decided once, on the server, and kept in `useState("language")`: the browser never reads the cookie while it hydrates,
// or a cookie written meanwhile (another tab) would make it pick another language than the server drew.
import type { Schemas } from "~/utils/gateway.gen";
import { languageCookie, languageOf } from "~/utils/locale";

export default defineNuxtPlugin({
  name: "debussy:language",
  dependsOn: ["i18n:plugin"],
  async setup(nuxtApp) {
    const known = useState<Schemas["Director"] | null>("director", () => null);
    if (import.meta.server) known.value = await useRequestFetch()<Schemas["Director"]>("/api/director").catch(() => null);
    const language = useState<string>("language", () => "");
    // A page drawn in the browser alone (`/`, cold start: `ssr: false`) has no server to decide: nothing to mismatch, the browser decides, with the same rule.
    if (import.meta.client && !language.value) known.value ??= await $fetch<Schemas["Director"]>("/api/director").catch(() => null);
    if (import.meta.server || !language.value) {
      const cookie = known.value?.instance ? useCookie<string | null>(languageCookie(known.value.instance)).value : null;
      language.value = languageOf(cookie, known.value?.language);
    }
    await (nuxtApp.$i18n as { setLocale(language: string): Promise<void> }).setLocale(language.value);
  },
});
