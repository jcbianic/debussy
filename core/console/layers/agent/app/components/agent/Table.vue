<script setup lang="ts">
// The agents as a table: its name and what it is for, its role, whom it works for, its current session (which leads to its page) and its
// status, what all its sessions cost.
import type { AgentView } from "../../utils/agents";

defineProps<{ agents: AgentView[] }>();
const COLUMNS: TableColumn[] = [
  { id: "name", label: "Agent" }, { id: "role", label: "Rôle" }, { id: "owner", label: "Pour" },
  { id: "session", label: "Session courante" }, { id: "cost", label: "Coût", class: "num" },
];
const rowAttrs = () => ({ "data-test": "agent-row" });
</script>

<template>
  <BaseTable :rows="agents" :columns="COLUMNS" :row-key="(a) => a.id" :row-attrs="rowAttrs" data-test="agents">
    <template #cell-name="{ row }">
      <span class="agent-name">{{ row.name }}</span>
      <span v-if="row.title" class="agent-title">{{ row.title }}</span>
    </template>
    <template #cell-owner="{ row }">{{ row.owner_name }}</template>
    <template #cell-session="{ row }">
      <span v-if="row.status" class="agent-session">
        <NuxtLink :to="agentSessionPath(row) ?? ''" class="agent-link">{{ row.session_name }}</NuxtLink>
        <SessionStatus :status="row.status" />
      </span>
      <span v-else class="agent-none">aucune encore</span>
    </template>
    <template #cell-cost="{ row }">{{ usd(row.cost_usd) }}</template>
  </BaseTable>
</template>
