<script setup lang="ts">
import type { LibraryFilter } from "../../../../../app/utils/libraryFilter";

const props = defineProps<{ filter: LibraryFilter; now: number }>();
const { t } = useI18n();
const view = useAgentConnectorsCatalogue(() => props.filter);
const found = computed(() => !!view.shown.value && (view.shown.value.entries.length > 0 || view.shown.value.seen.length > 0));
const filtered = computed(() => !!(props.filter.q || props.filter.source));
</script>

<template>
  <div data-test="connectors-region">
    <template v-if="!view.shown.value"><BaseEmpty v-if="!view.refused.value" data-test="connectors-reading">{{ t("agent.connector.catalogue.reading") }}</BaseEmpty></template>
    <slot v-else-if="filtered && !found" name="nomatch"><BaseEmpty data-test="connectors-nomatch">{{ t("agent.connector.catalogue.noMatch") }}</BaseEmpty></slot>
    <AgentConnectorsCatalogue v-else :catalogue="view.shown.value" :whole="view.whole.value!" :listing="view.agents.value" :now="now">
      <template #act="{ entry }"><AgentConnectorAddRegion :server="entry.server" /></template>
      <template #connect="{ entry, close }"><slot name="connect" :entry="entry" :close="close" /></template>
    </AgentConnectorsCatalogue>
  </div>
</template>
