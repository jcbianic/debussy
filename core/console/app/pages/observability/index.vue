<script setup lang="ts">
// The Observabilité page: it leads to its first tab, the first page of a layer that declares one (app/utils/observability.ts).
definePageMeta({ crumbs: [{ label: "Observabilité" }] });
useHead({ title: "Observabilité · Debussy" });
const [first] = useObservabilityTabs();
if (first) await navigateTo(first.to, { replace: true });
</script>

<template>
  <AppPage>
    <template #title>Observabilité</template>
    <BaseEmpty>Rien à observer pour l'instant.</BaseEmpty>
  </AppPage>
</template>
