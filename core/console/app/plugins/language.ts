// The language of the page, before anything draws (ADR 0082): GET /director gives the id (the cookie `debussy-lang-<id>` is one per instance) and a default for a browser with no cookie.
// Decided once on the server and kept in `useState("language")`: the browser never reads the cookie while it hydrates,
// or a cookie written meanwhile (another tab) would make it pick another language than the server drew.
import type { Schemas } from "~/utils/gateway.gen";
import { toRaw, type Ref } from "vue";
import { languageCookie, languageOf } from "~/utils/locale";
import { quickly } from "~/utils/said";

type Translate = Parameters<typeof quickly>[0];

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
    const i18n = nuxtApp.$i18n as unknown as { t: Translate; locale: Ref<string>; messages: Ref<Record<string, unknown>>; setLocale(language: string): Promise<void> };
    await i18n.setLocale(language.value);
    const t = quickly(i18n.t, () => i18n.locale.value, () => toRaw(i18n.messages.value)[i18n.locale.value]);
    i18n.t = t;
    nuxtApp.vueApp.config.globalProperties.$t = t as typeof nuxtApp.vueApp.config.globalProperties.$t;
  },
});
