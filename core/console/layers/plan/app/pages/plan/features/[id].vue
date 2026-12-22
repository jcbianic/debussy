<script setup lang="ts">
const route = useRoute();
const { t } = useI18n();
const key = computed(() => `feature:${String(route.params.id)}`);
const view = usePlanFeature(key);
await view.ready;
definePageMeta({ crumbs: [{ label: tk("plan.title"), to: `${planPath()}?vue=route` }] });
useHead({ title: () => view.feature.value?.title ?? t("plan.title") });
</script>

<template>
  <AppPage>
    <template #title>{{ view.feature.value?.title ?? t("plan.title") }}</template>
    <PlanFeatureRegion :feature-key="key" />
  </AppPage>
</template>
