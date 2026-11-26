<script setup lang="ts">
// The rows of an agent's connectors, in the order given (Agent sorts them): a server, its state (icon, word, and why when `init` or the
// rule says), its last run (when, and its session) and its calls over the window. Presenter of Connectors.vue.
import { ago } from "../../../../../app/utils/format.ts";
import { connectorCalls, connectorSession, connectorState, type ConnectorLine } from "../../utils/agentConnectors.ts";

defineProps<{ rows: ConnectorLine[]; columns: TableColumn[]; rowAttrs: (l: ConnectorLine) => Record<string, unknown>; now: number }>();
const { t } = useI18n();
const tongue = useTongue();
const why = (l: ConnectorLine) => (l.state === "undeclared" ? t("agent.connector.notInKey") : l.state === "undefined" ? t("agent.connector.notInToml") : l.status);
</script>

<template>
  <BaseTable :rows="rows" :columns="columns" :row-key="(l) => l.server" :row-attrs="rowAttrs" class="mcp-table">
    <template #cell-server="{ row }"><span class="mcp-name">{{ row.server }}</span></template>
    <template #cell-state="{ row }">
      <span class="pill" :data-tone="connectorState(row.state, tongue).tone" data-test="agent-mcp-state"><UIcon :name="connectorState(row.state, tongue).icon" class="icon-s" aria-hidden="true" />{{ connectorState(row.state, tongue).label }}</span>
      <span v-if="why(row)" class="mcp-why agent-title">{{ why(row) }}</span>
    </template>
    <template #cell-run="{ row }">
      <span v-if="row.at" class="mcp-run">{{ ago(row.at, now, tongue) }} · <SessionLink :session="connectorSession(row)" /></span>
      <span v-else class="mcp-run">—</span>
    </template>
    <template #cell-calls="{ row }"><span class="mcp-calls" :aria-label="connectorCalls(row, tongue).label">{{ connectorCalls(row, tongue).text }}</span></template>
  </BaseTable>
</template>
