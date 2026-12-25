<script setup lang="ts">
definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title") }], library: { label: tk("agent.libraryPage.viewConnectors"), order: 15 }, reads: () => [agentLibraryReads().connectors()] });
const { t } = useI18n();
const bar = useLibraryBar();
const now = useNow();
useHead({ title: () => t("agent.libraryPage.title") });
</script>

<template>
  <AppPage keep-tools>
    <template #title>{{ t("agent.libraryPage.title") }}</template>
    <template #tools><BaseLibraryBar v-bind="bar.props.value" v-on="bar.on" /></template>
    <AgentConnectorsCatalogueRegion :filter="bar.filter.value" :now="now">
      <template #connect="{ entry, close }"><AccountConnectRegion :server="entry.server" @close="close" /></template>
      <template #nomatch><BaseLibraryEmpty v-bind="bar.empty.value" v-on="bar.on" /></template>
    </AgentConnectorsCatalogueRegion>
  </AppPage>
</template>
