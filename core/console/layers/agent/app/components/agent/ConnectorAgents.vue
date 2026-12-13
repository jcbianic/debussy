<script setup lang="ts">
// A server's uses, one row per agent: its face and name (a link to its Connectors tab), its mode (an agent with no key that got the server from the
// account says « compte »), its state, its calls over 30 days and its last run, and « Détacher » for an agent whose key names the server (not for « compte »: nothing to detach). Presenter: it emits `detach`.
import { ago } from "../../../../../app/utils/format.ts";
import { connectorCalls, connectorMode, connectorSession, connectorState, type ConnectorUse } from "../../utils/agentConnectors.ts";
import type { AgentListing } from "../../utils/assignments";

const props = defineProps<{ uses: ConnectorUse[]; listing: AgentListing | null | undefined; now: number }>();
const emit = defineEmits<{ detach: [agent: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const known = (id: string) => props.listing?.agents.find((a) => a.id === id);
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "agent", label: t("agent.connector.page.colAgent") }, { id: "mode", label: t("agent.connector.page.colMode") }, { id: "state", label: t("agent.connector.page.colState") },
  { id: "calls", label: t("agent.connector.page.colCalls") }, { id: "run", label: t("agent.connector.page.colRun") }, { id: "act", label: "" },
]);
</script>

<template>
  <BaseTable :rows="uses" :columns="COLUMNS" :row-key="(u) => u.agent" :row-attrs="(u) => ({ 'data-test': 'connector-agent', 'data-agent': u.agent })" class="mcp-table">
    <template #cell-agent="{ row }">
      <BasePersonaFace v-if="known(row.agent)" :persona="skillHolders([row.agent], listing)[0]!.persona" size="s" />
      <NuxtLink v-if="known(row.agent)" :to="{ path: agentPath(row.agent), query: agentTabQuery('connectors') }" class="mcp-name" data-test="connector-agent-link">{{ known(row.agent)!.name }}</NuxtLink>
      <BaseRole v-if="known(row.agent)" :title="known(row.agent)!.title" :description="known(row.agent)!.description" />
      <span v-else class="mcp-name">{{ row.agent_name || row.agent }}</span>
    </template>
    <template #cell-mode="{ row }"><span class="pill" data-outline :data-mode="row.mode"><UIcon :name="connectorMode(row.mode, tongue).icon" class="icon-s" aria-hidden="true" />{{ connectorMode(row.mode, tongue).label }}</span></template>
    <template #cell-state="{ row }"><span class="pill" :data-tone="connectorState(row.state, tongue).tone"><UIcon :name="connectorState(row.state, tongue).icon" class="icon-s" aria-hidden="true" />{{ connectorState(row.state, tongue).label }}</span></template>
    <template #cell-calls="{ row }"><span class="mcp-calls" :aria-label="connectorCalls(row, tongue).label">{{ connectorCalls(row, tongue).text }}</span></template>
    <template #cell-run="{ row }">
      <span v-if="row.at" class="mcp-run">{{ ago(row.at, now, tongue) }} · <SessionLink :session="connectorSession(row)" /></span>
      <span v-else class="mcp-run">—</span>
    </template>
    <template #cell-act="{ row }">
      <UButton v-if="row.mode === 'strict'" size="xs" color="neutral" variant="ghost" icon="i-lucide-unplug" :label="t('agent.connector.act.detachFrom')" :aria-label="t('agent.connector.act.detach', { name: row.agent_name || row.agent })" data-test="connector-agent-detach" @click="emit('detach', row.agent)" />
    </template>
  </BaseTable>
</template>
