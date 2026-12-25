<script setup lang="ts">
const route = useRoute();
const { t } = useI18n();
const key = computed(() => `feature:${String(route.params.id)}`);
const view = usePlanFeature(key);
await view.ready;
definePageMeta({ crumbs: [{ label: tk("plan.title"), to: `${planPath()}?vue=route` }], reads: ({ params }) => [planReads().feature(`feature:${String(params.id)}`)] });
// a trail, not a named param: the param is a number, which a card's crumb may hold too
useCrumbs(() => view.feature.value ? [{ label: t("plan.title"), to: `${planPath()}?vue=route` }, { label: view.feature.value.title, verbatim: true }] : undefined);
useHead({ title: () => view.feature.value?.title ?? t("plan.title") });
</script>

<template>
  <AppPage>
    <template #title>{{ view.feature.value?.title ?? t("plan.title") }}</template>
    <template v-if="view.feature.value" #meta><PlanFeatureMeta :feature="view.feature.value" /></template>
    <PlanFeatureRegion :feature-key="key" />
  </AppPage>
</template>
