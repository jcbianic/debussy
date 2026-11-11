<script setup lang="ts">
// The assignments as a table: its name and what it is for, its role, whom it works for, its current session (which leads to its page) and its
// status, what all its sessions cost. On an agent's page (`version`), the version of the agent it was born of in place of its role (the
// agent itself), and an archived one says so. One that changed session at its threshold (ADR 0042, D5) says which of its sessions is current.
import type { AgentAssignment, AssignmentView } from "../../utils/assignments";

const props = defineProps<{ assignments: (AssignmentView & Partial<Pick<AgentAssignment, "version">>)[]; version?: boolean }>();
const columns = computed<TableColumn[]>(() => [
  { id: "name", label: "Affectation" }, props.version ? { id: "version", label: "Version" } : { id: "role", label: "Rôle" },
  { id: "owner", label: "Pour" }, { id: "session", label: "Session courante" }, { id: "cost", label: "Coût", class: "num" },
]);
const rowAttrs = () => ({ "data-test": "assignment-row" });
</script>

<template>
  <BaseTable :rows="assignments" :columns="columns" :row-key="(a) => a.id" :row-attrs="rowAttrs" data-test="assignments">
    <template #cell-name="{ row }">
      <span class="assignment-name">{{ row.name }}</span>
      <span v-if="row.title" class="assignment-title">{{ row.title }}</span>
      <span v-if="row.archived" class="assignment-title">archivée</span>
    </template>
    <template #cell-version="{ row }">v{{ row.version }}</template>
    <template #cell-owner="{ row }">{{ row.owner_name }}</template>
    <template #cell-session="{ row }">
      <span v-if="row.current" class="assignment-session">
        <SessionLink :session="row.current" />
        <SessionStatus :status="row.current.status" />
        <span
          v-if="row.sessions > 1" class="assignment-title" data-test="assignment-renewed"
          :title="`a changé de session ${row.sessions - 1} fois, à son seuil : les précédentes sont archivées`"
        >{{ row.sessions }}ᵉ session</span>
      </span>
      <span v-else class="assignment-none">aucune encore</span>
    </template>
    <template #cell-cost="{ row }">{{ usd(row.cost_usd) }}</template>
  </BaseTable>
</template>
