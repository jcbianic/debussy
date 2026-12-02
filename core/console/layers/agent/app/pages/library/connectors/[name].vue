<script setup lang="ts">
// Orchestrator: a server's page (ADR 0098, card 307): `/library/connectors/<name>`. The region reads and draws; the page gives it the name and the clock.
const { t } = useI18n();
definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title"), to: "/library/connectors" }, { param: "name", verbatim: true }] });
const route = useRoute();
const name = computed(() => String(route.params.name));
const now = useNow();
useHead({ title: name });
</script>

<template>
  <AppPage>
    <template #title>{{ name }}</template>
    <AgentConnectorRegion :name="name" :now="now" />
  </AppPage>
</template>
