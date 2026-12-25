<script setup lang="ts">
definePageMeta({ crumbs: [{ label: tk("account.title") }], reads: () => { const read = accountReads(); return [read.providers(), read.quota(), read.quota("vibe")]; } });
const { t } = useI18n();
// the page waits for the first read so the server and the browser draw the same (ADR 0104 D3)
await useAccountProviders().ready;
useHead({ title: () => t("account.title") });
</script>

<template>
  <AppPage>
    <template #title>{{ t("account.title") }}</template>
    <AccountProvidersRegion />
  </AppPage>
</template>
