<script setup lang="ts">
// Orchestrator: the view Connectors of the Library (ADR 0098; each view is a page, `/library/<kind>`): the MCP servers of the instance (mcp.toml and those
// the agents name), their state, the agents that use them and their calls over 30 days, then the connectors the runs saw. Read when shown, never polled:
// the region reads and the presenters only show; it composes the account layer's login region under a server that asks for it (D6). When the bar's filter leaves nothing here, `BaseLibraryEmpty` says where the results are.
definePageMeta({ crumbs: [{ label: tk("agent.libraryPage.title") }], library: { label: tk("agent.libraryPage.viewConnectors"), order: 15 } });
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
