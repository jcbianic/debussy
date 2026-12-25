<script setup lang="ts">
definePageMeta({ crumbs: [{ label: tk("shell.observability.label"), to: "/observability" }, { label: tk("account.quota") }], observability: { label: tk("account.quota"), order: 20 },
  reads: () => { const read = accountReads(); return [read.providers(), read.quota(), read.history("24h")]; } });
const { t } = useI18n();
useHead({ title: () => t("shell.titleIn", { page: t("account.quota"), section: t("shell.observability.label") }) });
const tabs = useObservabilityTabs();
const counts = useObservabilityCounts();
</script>

<template>
  <AppPage>
    <template #title>{{ t("shell.observability.label") }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span>{{ t("account.meta") }}</span></BaseMeta></template>
    <BaseTabs :tabs="tabs" :label="t('shell.observability.label')" :counts="counts" />
    <AccountQuotaRegion />
  </AppPage>
</template>
