<script setup lang="ts">
// One server of the instance's catalogue, a row of `skills-row--cols`: its name and its variables, its state (icon, word, and what `init` said), the
// agents that use it, its calls over 30 days and its last run, then the slot `act` for « Ajouter à un agent » (the region fills it). A server no `mcp.toml` defines says so and has no variable. Presenter.
import { ago } from "../../../../../app/utils/format.ts";
import { connectorCalls, connectorPath, connectorSession, connectorState, type ConnectorEntry } from "../../utils/agentConnectors.ts";
import type { AgentListing } from "../../utils/assignments";

const props = defineProps<{ entry: ConnectorEntry; listing?: AgentListing | null; now: number; connecting?: boolean }>();
const emit = defineEmits<{ connect: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const state = computed(() => connectorState(props.entry.state, tongue.value));
const calls = computed(() => connectorCalls({ state: props.entry.state, ok: props.entry.ok, ko: props.entry.ko }, tongue.value));
const status = computed(() => props.entry.uses.map((u) => u.status).find((s) => s && s !== "failed" && s !== "connected") ?? "");   // what init said (needs-auth), once
const connectable = computed(() => props.entry.kind === "remote" && status.value === "needs-auth");   // only a server with an address has a login (Account.connect)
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
