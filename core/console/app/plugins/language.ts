// The language of the page, before anything draws (ADR 0082): GET /director gives the id (the cookie `debussy-lang-<id>` is one per instance) and a default for a browser with no cookie.
// Decided once on the server and kept in `useState("language")`: the browser never reads the cookie while it hydrates,
// or a cookie written meanwhile (another tab) would make it pick another language than the server drew.
// At the door (`atTheDoor`) a browser with no cookie is answered in its own language, and in the instance's once past it: decided again when a navigation crosses the door.
import type { Schemas } from "~/utils/gateway.gen";
import { toRaw, type Ref } from "vue";
import { atTheDoor, browserLanguage, languageCookie, languageOf, pluralRules } from "~/utils/locale";
import { quickly } from "~/utils/said";

type Translate = Parameters<typeof quickly>[0];

export default defineNuxtPlugin({
  name: "debussy:language",
  dependsOn: ["i18n:plugin"],
  async setup(nuxtApp) {
    const known = useState<Schemas["Director"] | null>("director", () => null);
    const language = useState<string>("language", () => "");
    const asked = import.meta.server ? useRequestHeaders(["accept-language"])["accept-language"] : navigator.languages.join(",");
    const i18n = nuxtApp.$i18n as unknown as { t: Translate; locale: Ref<string>; messages: Ref<Record<string, unknown>>; setLocale(language: string): Promise<void> };
    const speak = (language: string) => i18n.setLocale(language);
    const decide = (door: boolean) => {
      const cookie = known.value?.instance ? useCookie<string | null>(languageCookie(known.value.instance)).value : null;
      return languageOf(cookie, known.value?.language, door ? browserLanguage(asked) : "");
    };
    let door = atTheDoor(useRequestURL().pathname);
    if (import.meta.client) addRouteMiddleware("debussy:language", async (to) => {
      if (atTheDoor(to.path) === door) return;
      door = atTheDoor(to.path);
      language.value = decide(door);
      await speak(language.value);
    }, { global: true });
    if (import.meta.server) known.value = await useServerFetch()<Schemas["Director"]>("/api/director").catch(() => null);
    // A page drawn in the browser alone (`/`, cold start: server/utils/warm.ts) has no server to decide: nothing to mismatch, the browser decides, with the same rule.
    if (import.meta.client && !language.value) known.value ??= await $fetch<Schemas["Director"]>("/api/director").catch(() => null);
    if (import.meta.server || !language.value) language.value = decide(door);
    await speak(language.value);
    const t = quickly(i18n.t, () => i18n.locale.value, () => toRaw(i18n.messages.value)[i18n.locale.value], pluralRules);
    i18n.t = t;
    nuxtApp.vueApp.config.globalProperties.$t = t as typeof nuxtApp.vueApp.config.globalProperties.$t;
  },
});
