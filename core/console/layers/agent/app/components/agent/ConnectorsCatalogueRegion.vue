<script setup lang="ts">
// The region of the Library's view Connectors (ADR 0104 D3): it reads the catalogue and the agents' names through useAgentConnectorsCatalogue, narrows the
// rows by the term it is given and draws the presenter, or what stands in its place: the reading, the failure, no row under the term. It binds no key.
import type { LibraryFilter } from "../../../../../app/utils/libraryFilter";

const props = defineProps<{ filter: LibraryFilter; now: number }>();
const { t } = useI18n();
const view = useAgentConnectorsCatalogue(() => props.filter);
const found = computed(() => !!view.shown.value && (view.shown.value.entries.length > 0 || view.shown.value.seen.length > 0));
const filtered = computed(() => !!(props.filter.q || props.filter.source));
</script>

<template>
  <div data-test="connectors-region">
    <BaseNotice v-if="view.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="connectors-error">{{ view.failure.value }}</BaseNotice>
    <BaseEmpty v-else-if="!view.shown.value">{{ t("agent.connector.catalogue.reading") }}</BaseEmpty>
    <slot v-else-if="filtered && !found" name="nomatch"><BaseEmpty data-test="connectors-nomatch">{{ t("agent.connector.catalogue.noMatch") }}</BaseEmpty></slot>
    <AgentConnectorsCatalogue v-else :catalogue="view.shown.value" :whole="view.whole.value!" :listing="view.agents.value" :now="now">
      <template #act="{ entry }"><AgentConnectorAddRegion :server="entry.server" /></template>
      <template #connect="{ entry, close }"><slot name="connect" :entry="entry" :close="close" /></template>
    </AgentConnectorsCatalogue>
  </div>
</template>
