<script setup lang="ts">
// What stands around every page, the page of an error too (app.vue, error.vue).
// The language of the console follows vue-i18n's (ADR 0082): Nuxt UI's own texts (close, the empty lists, the accessibility labels) and <html lang>.
import { en, fr } from "@nuxt/ui/locale";
import type { Language } from "~/utils/locale";

const ui = { fr, en };   // never `import *`: Nuxt UI has sixty languages, and the bundle would carry them all

const { locale } = useI18n();
const messages = computed(() => ui[locale.value as Language]);
useHead({ htmlAttrs: { lang: locale } });   // not useLocaleHead(): it warns that `baseUrl` is missing at each navigation, for SEO tags we do not draw
// WebKit fires no focusout when the focused toast goes: the others stayed paused. The mouse gives a toast no focus.
onMounted(() => document.addEventListener("mousedown", (e) => { if ((e.target as Element).closest("ol[data-slot=viewport]")) e.preventDefault(); }));
</script>

<template>
  <UApp :locale="messages" :toaster="{ position: 'top-right' }">
    <slot />
  </UApp>
</template>
