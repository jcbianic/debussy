// The catalogues are read, never watched: raw in the browser, before the first is loaded, or vue-i18n wraps each of their five thousand keys in a reactive proxy, and each
// word a page draws depends on every step of its key. A change of language draws the page again by the language, not by its messages.
import { markRaw, type Ref } from "vue";

export default defineNuxtPlugin({
  name: "debussy:catalogues",
  enforce: "pre",
  setup(nuxtApp) {
    nuxtApp.hooks.hookOnce("i18n:beforeLocaleSwitch", () => {
      const i18n = nuxtApp.$i18n as unknown as { localeCodes: Ref<string[]>; setLocaleMessage(code: string, messages: object): void };
      for (const code of i18n.localeCodes.value) i18n.setLocaleMessage(code, markRaw({}));
    });
  },
});
