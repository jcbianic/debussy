<script setup lang="ts">
import { ago } from "../../../../../app/utils/format.ts";
import { connectorCalls, connectorPath, connectorSession, connectorState, type ConnectorEntry } from "../../utils/agentConnectors.ts";
import type { AgentListing } from "../../utils/assignments";

const props = defineProps<{ entry: ConnectorEntry; listing?: AgentListing | null; now: number; connecting?: boolean }>();
const emit = defineEmits<{ connect: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const state = computed(() => connectorState(props.entry.state, tongue.value));
const calls = computed(() => connectorCalls({ state: props.entry.state, ok: props.entry.ok, ko: props.entry.ko }, tongue.value));
const status = computed(() => props.entry.uses.map((u) => u.status).find((s) => s && s !== "failed" && s !== "connected") ?? "");
const connectable = computed(() => props.entry.connectable);
</script>

<template>
  <li :id="`mcp-${entry.server}`" class="skills-row skills-row--cols connector-row" data-test="connector-row" :data-server="entry.server">
    <div class="skills-row__main">
      <NuxtLink :to="connectorPath(entry.server)" class="agent-skill-name mono" data-test="connector-name">{{ entry.server }}</NuxtLink>
      <span v-if="!entry.defined" class="agent-title skills-row__desc" data-test="connector-undefined">{{ t("agent.connector.catalogue.notDefined") }}</span>
      <AgentConnectorKind :kind="entry.kind" />
      <AgentConnectorVariables :variables="entry.variables" />
    </div>
    <span class="skills-row__state">
      <span class="pill" :data-tone="state.tone" data-test="connector-state"><UIcon :name="state.icon" class="icon-s" aria-hidden="true" />{{ state.label }}</span>
      <UButton v-if="connectable" size="xs" color="neutral" variant="outline" icon="i-lucide-log-in" :label="t('agent.connector.catalogue.connect')" :aria-expanded="!!connecting" data-test="connector-connect" @click="emit('connect')" />
      <span v-else-if="status" class="mcp-why agent-title" data-test="connector-status">{{ status }}</span>
      <span v-if="entry.state === 'failed' && entry.kind === 'local'" class="mcp-why agent-title" data-test="connector-why">{{ t("agent.connector.catalogue.localWhy") }}</span>
    </span>
    <span class="skills-row__agents"><AgentSkillHolders tab="connectors" :ids="[...new Set(entry.uses.map((u) => u.agent))]" :listing="listing" /></span>
    <span class="mcp-calls" :aria-label="calls.label" data-test="connector-calls">{{ calls.text }}</span>
    <span class="mcp-run" data-test="connector-run">
      <template v-if="entry.at">{{ ago(entry.at, now, tongue) }} · <SessionLink :session="connectorSession(entry)" /></template>
      <template v-else>—</template>
    </span>
    <span class="mcp-add"><slot name="act" :entry="entry" /></span>
    <div v-if="connecting" class="connector-row__connect"><slot name="connect" :entry="entry" /></div>
  </li>
</template>
