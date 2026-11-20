<script setup lang="ts">
// An agent's versions, newest first (ADR 0042, D2): its instructions and its permissions when an assignment was born, its fingerprint, when
// the first of its assignments was born, how many were and what they cost, always shown together (D9); the one the core and the instance
// declare now says so.
import type { AgentVersion } from "../../utils/assignments";

defineProps<{ versions: AgentVersion[] }>();
const COLUMNS: TableColumn[] = [
  { id: "number", label: "Version" }, { id: "since", label: "Depuis" }, { id: "assignments", label: "Affectations", class: "num" },
  { id: "cost", label: "Coût", class: "num" },
];
const rowAttrs = () => ({ "data-test": "agent-version" });
const { shortTime } = useFormat();
</script>

<template>
  <BaseTable :rows="versions" :columns="COLUMNS" :row-key="(v) => v.number" :row-attrs="rowAttrs" data-test="agent-versions">
    <template #cell-number="{ row }">
      <span class="agent-name">v{{ row.number }}</span>
      <BasePill v-if="row.declared" tone="active">déclarée</BasePill>
      <span class="agent-title mono">{{ row.fingerprint }}</span>
    </template>
    <template #cell-since="{ row }">{{ shortTime(row.since) }}</template>
    <template #cell-assignments="{ row }">{{ row.assignments }}</template>
    <template #cell-cost="{ row }">{{ usd(row.cost_usd) }}</template>
  </BaseTable>
</template>
