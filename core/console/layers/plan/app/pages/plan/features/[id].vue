<script setup lang="ts">
// Orchestrator: the page of a feature (ADR 0110), `/plan/features/<id>`: where it leads, how far it has come and what it holds. The page reads
// the feature first (so the server draws what the browser will) and its crumbs lead back to the road.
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
