<script setup lang="ts">
// The assignments as a table: its name and what it is for, its role, whom it works for, its current session (which leads to its page) and its
// status, what all its sessions cost. On an agent's page (`version`), the version of the agent it was born of in place of its role (the
// agent itself), and an archived one says so. One that changed session at its threshold (ADR 0042, D5) says which of its sessions is current.
import type { AgentAssignment, AssignmentView } from "../../utils/assignments";

const props = defineProps<{ assignments: (AssignmentView & Partial<Pick<AgentAssignment, "version">>)[]; version?: boolean }>();
const { t } = useI18n();
const columns = computed<TableColumn[]>(() => [
  { id: "name", label: t("agent.col.name") }, props.version ? { id: "version", label: t("agent.col.version") } : { id: "role", label: t("agent.col.role") },
  { id: "owner", label: t("agent.col.owner") }, { id: "session", label: t("agent.col.session") }, { id: "cost", label: t("agent.col.cost"), class: "num" },
]);
const rowAttrs = () => ({ "data-test": "assignment-row" });
</script>

<template>
  <BaseTable :rows="assignments" :columns="columns" :row-key="(a) => a.id" :row-attrs="rowAttrs" data-test="assignments">
    <template #cell-name="{ row }">
      <span class="assignment-name">{{ row.name }}</span>
      <span v-if="row.title" class="assignment-title">{{ row.title }}</span>
      <span v-if="row.archived" class="assignment-title">{{ $t('agent.table.archived') }}</span>
    </template>
    <template #cell-version="{ row }">{{ `v${row.version}` }}</template>
    <template #cell-owner="{ row }">{{ row.owner_name }}</template>
    <template #cell-session="{ row }">
      <span v-if="row.current" class="assignment-session">
        <SessionLink :session="row.current" />
        <SessionStatus :status="row.current.status" />
        <span
          v-if="row.sessions > 1" class="assignment-title" data-test="assignment-renewed"
          :title="$t('agent.table.renewedTitle', { n: row.sessions - 1 })"
        >{{ $t('agent.table.renewed', { n: row.sessions }) }}</span>
      </span>
      <span v-else class="assignment-none">{{ $t('agent.table.none') }}</span>
    </template>
    <template #cell-cost="{ row }">{{ usd(row.cost_usd) }}</template>
  </BaseTable>
</template>
