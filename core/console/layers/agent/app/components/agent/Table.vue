<script setup lang="ts">
// The assignments as a table: its name and what it is for, its role, whom it works for, its current session (which leads to its page) and its
// status, what all its sessions cost.
import type { AssignmentView } from "../../utils/assignments";

defineProps<{ assignments: AssignmentView[] }>();
const COLUMNS: TableColumn[] = [
  { id: "name", label: "Affectation" }, { id: "role", label: "Rôle" }, { id: "owner", label: "Pour" },
  { id: "session", label: "Session courante" }, { id: "cost", label: "Coût", class: "num" },
];
const rowAttrs = () => ({ "data-test": "assignment-row" });
</script>

<template>
  <BaseTable :rows="assignments" :columns="COLUMNS" :row-key="(a) => a.id" :row-attrs="rowAttrs" data-test="assignments">
    <template #cell-name="{ row }">
      <span class="assignment-name">{{ row.name }}</span>
      <span v-if="row.title" class="assignment-title">{{ row.title }}</span>
    </template>
    <template #cell-owner="{ row }">{{ row.owner_name }}</template>
    <template #cell-session="{ row }">
      <span v-if="row.current" class="assignment-session">
        <SessionLink :session="row.current" />
        <SessionStatus :status="row.current.status" />
      </span>
      <span v-else class="assignment-none">aucune encore</span>
    </template>
    <template #cell-cost="{ row }">{{ usd(row.cost_usd) }}</template>
  </BaseTable>
</template>
