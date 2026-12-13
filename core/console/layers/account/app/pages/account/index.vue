<script setup lang="ts">
// The page of the accounts: the accounts the sessions run under, a section per provider (card 463): Claude Code's then Mistral Vibe's, the same
// region that takes its harness and draws the same anatomy at every state (head, steps, foot). Each reads and acts apart from the other: one
// failing does not hide the other. The page opens empty on a new instance: the Director adds the providers (AccountProvidersRegion).
definePageMeta({ crumbs: [{ label: tk("account.title") }] });
const { t } = useI18n();
// The first read is done on the server: the page waits for it, so that the server and the browser draw the same (ADR 0104 D3).
await useAccountProviders().ready;
useHead({ title: () => t("account.title") });
</script>

<template>
  <AppPage>
    <template #title>{{ t("account.page") }}</template>
    <AccountProvidersRegion />
  </AppPage>
</template>
