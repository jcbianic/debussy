<script setup lang="ts">
// The Observabilité page: it leads to its first tab, the first page of a layer that declares one (app/utils/observability.ts).
definePageMeta({ crumbs: [{ label: tk("shell.observability.label") }] });
const { t } = useI18n();
useHead({ title: () => t("shell.observability.label") });
const [first] = useObservabilityTabs().value;
if (first) await navigateTo(first.to, { replace: true });
</script>

<template>
  <AppPage>
    <template #title>{{ $t('shell.observability.title') }}</template>
    <BaseEmpty>{{ $t('shell.observability.empty') }}</BaseEmpty>
  </AppPage>
</template>
