<script setup lang="ts">
// The agents as a table: each with the first line of what it is, who declares it (the core, the instance's file, or both), its model and
// effort, the persona it presents itself as, how many assignments have it and what they cost; its name (`shown`) leads to its page and its id has its copy button (`copy`, the page puts it on the clipboard). An agent file that does
// not read says why.
import type { AgentView } from "../../utils/assignments";
import { tk, type MessageKey } from "../../../../../app/utils/i18n.ts";

defineProps<{ agents: AgentView[] }>();
defineEmits<{ copy: [id: string] }>();
const { t } = useI18n();
const label = useLabel();
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "role", label: t("agent.col.agent") }, { id: "declared", label: t("agent.col.declared") }, { id: "model", label: t("agent.col.model") },
  { id: "persona", label: t("agent.col.persona") }, { id: "assignments", label: t("agent.col.assignments"), class: "num" }, { id: "cost", label: t("agent.col.cost"), class: "num" },
]);
const BY: Record<string, MessageKey> = { core: tk("agent.rail.core"), instance: tk("agent.rail.instance") };
const firstLine = (text: string) => text.split("\n").find((l) => l.trim()) ?? "";
const rowAttrs = () => ({ "data-test": "agent-row" });
</script>

<template>
  <BaseTable :rows="agents" :columns="COLUMNS" :row-key="(r) => r.id" :row-attrs="rowAttrs" data-test="agents">
    <template #cell-role="{ row }">
      <NuxtLink :to="agentPath(row.id)" class="agent-name agent-link">{{ row.shown }}</NuxtLink>
      <BaseCopyId :id="row.id" @copy="(id) => $emit('copy', id)" />
      <span v-if="firstLine(row.instructions)" class="agent-title agent-brief" :title="firstLine(row.instructions)">{{ firstLine(row.instructions) }}</span>
      <span v-if="row.error" class="agent-error" data-test="agent-error">{{ row.error }}</span>
    </template>
    <template #cell-declared="{ row }">{{ row.declared_by.map((w) => (BY[w] ? label(BY[w]) : w)).join(" + ") || $t('agent.rail.nobody') }}</template>
    <template #cell-model="{ row }">{{ row.model || "—" }}<span v-if="row.effort" class="agent-title">{{ $t('agent.roster.effort', { effort: row.effort }) }}</span></template>
    <template #cell-persona="{ row }">{{ row.name || "—" }}</template>
    <template #cell-assignments="{ row }">{{ row.assignments }}</template>
    <template #cell-cost="{ row }">{{ usd(row.cost_usd) }}</template>
  </BaseTable>
</template>
