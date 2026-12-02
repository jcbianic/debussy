<script setup lang="ts">
// A server's tools over 30 days, the busiest first: the tool (no server prefix), its calls, its failures and their share as a thin bar, the faces of the
// agents that called it and its last call. Above it, since when the detail runs; under it, dim, the calls of the runs before it. Presenter.
import { ago, dayTime } from "../../../../../app/utils/format.ts";
import type { AgentListing } from "../../utils/assignments";
import type { ConnectorTool } from "../../utils/agentConnectors.ts";

const props = defineProps<{ tools: readonly ConnectorTool[]; since: string; beforeOk: number; beforeKo: number; listing: AgentListing | null | undefined; now: number }>();
const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
const rows = computed(() => props.tools.map((x) => ({ ...x, calls: x.ok + x.ko, share: x.ok + x.ko ? x.ko / (x.ok + x.ko) : 0 })).sort((a, b) => b.calls - a.calls));
const when = computed(() => dayTime(props.since, zone.value, tongue.value).split(",")[0]);
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "tool", label: t("agent.connector.page.colTool") }, { id: "calls", label: t("agent.connector.page.colCalls") }, { id: "ko", label: t("agent.connector.page.colFailures") },
  { id: "share", label: t("agent.connector.page.colShare") }, { id: "agents", label: t("agent.connector.page.colAgents") }, { id: "last", label: t("agent.connector.page.colLast") },
]);
</script>

<template>
  <div>
    <p class="agent-tools__since" data-test="tools-since">{{ t("agent.connector.page.toolsSince", { when }) }}</p>
    <BaseTable :rows="rows" :columns="COLUMNS" :row-key="(r) => r.tool" :row-attrs="() => ({ 'data-test': 'connector-tool' })" class="mcp-table">
      <template #cell-tool="{ row }"><code class="mcp-name">{{ row.tool }}</code></template>
      <template #cell-calls="{ row }"><span class="num">{{ row.calls }}</span></template>
      <template #cell-ko="{ row }"><span class="num">{{ row.ko }}</span></template>
      <template #cell-share="{ row }"><span class="agent-tools__share" :style="{ '--sk-share': row.share }" :title="`${Math.round(row.share * 100)} %`"><i /></span></template>
      <template #cell-agents="{ row }"><AgentSkillHolders tab="connectors" :ids="row.agents.map((a) => a.id)" :listing="listing" /></template>
      <template #cell-last="{ row }"><span class="mcp-run">{{ row.last ? ago(row.last, now, tongue) : "—" }}</span></template>
    </BaseTable>
    <p v-if="beforeOk || beforeKo" class="agent-tools__before" data-test="tools-before">{{ t("agent.connector.page.toolsBefore", { when, ok: beforeOk, ko: beforeKo }) }}</p>
  </div>
</template>
