<script setup lang="ts">
definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title"), to: "/library/connectors" }, { param: "name", verbatim: true }], reads: ({ params }) => { const read = agentLibraryReads(); return [read.connector(String(params.name)), read.agents(), read.connectors()]; } });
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
