<script setup lang="ts">
// The language of the console follows vue-i18n's (ADR 0069): Nuxt UI's own texts (close, the empty lists, the accessibility labels) and <html lang>.
import * as ui from "@nuxt/ui/locale";
import type { Language } from "./utils/locale";

const { locale } = useI18n();
const messages = computed(() => ui[locale.value as Language]);
const head = useLocaleHead({ lang: true, dir: false, seo: false });
useHead({ htmlAttrs: { lang: computed(() => head.value.htmlAttrs?.lang) } });
</script>

<template>
  <UApp :locale="messages" :toaster="{ position: 'top-right' }">
    <NuxtLayout>
      <NuxtPage />
    </NuxtLayout>
  </UApp>
</template>
