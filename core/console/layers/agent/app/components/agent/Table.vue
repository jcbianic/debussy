<script setup lang="ts">
import type { AgentAssignment, AssignmentView } from "../../utils/assignments";
import type { Owners } from "../../../../../app/utils/owner";

const props = defineProps<{ assignments: (AssignmentView & Partial<Pick<AgentAssignment, "version">>)[]; version?: boolean; oneVersion?: boolean; owners?: Owners; now: number }>();
const { t } = useI18n();
const { ago, usd } = useFormat();
const tongue = useTongue();
const columns = computed<TableColumn[]>(() => [
  { id: "name", label: t("agent.col.name") },
  ...(props.oneVersion ? [] : [props.version ? { id: "version", label: t("agent.col.version") } : { id: "role", label: t("agent.col.agent") }]),
  { id: "owner", label: t("agent.col.owner") }, { id: "cost", label: t("agent.col.cost"), class: "num" }, { id: "session", label: t("agent.col.sessionShort"), hint: t("agent.col.sessionHint") },
]);
const rowAttrs = () => ({ "data-test": "assignment-row" });
const forWhom = (a: AssignmentView) => ownerShown(props.owners ?? {}, a.owner, a.owner_name, tongue.value);
</script>

<template>
  <BaseTable :rows="assignments" :columns="columns" :row-key="(a) => a.id" :row-attrs="rowAttrs" data-test="assignments">
    <template #cell-name="{ row }">
      <span class="agent-what__line"><span class="agent-what" data-test="assignment-what" :title="row.title || row.label || row.name">{{ row.title || row.label || row.name }}</span><SessionStatus v-if="row.current" :status="row.current.status" /></span>
      <span class="agent-title" data-test="assignment-detail">
        <span class="agent-mono">{{ row.label || row.name }}</span> · {{ ago(row.born_at, now) }}<template v-if="row.archived"> · {{ t('agent.table.archived') }}</template>
      </span>
    </template>
    <template #cell-role="{ row }">
      <NuxtLink :to="agentPath(row.role)" class="agent-link" data-test="assignment-agent">{{ row.role_name || row.role }}</NuxtLink>
    </template>
    <template #cell-version="{ row }">{{ `v${row.version}` }}</template>
    <template #cell-owner="{ row }">
      <span class="agent-owner" data-test="assignment-owner">
        <UIcon :name="forWhom(row).icon" class="icon-s" />
        <NuxtLink v-if="forWhom(row).to" :to="forWhom(row).to" class="agent-link">{{ forWhom(row).label }}</NuxtLink>
        <template v-else>{{ forWhom(row).label }}</template>
      </span>
    </template>
    <template #cell-session="{ row }">
      <span v-if="row.current" class="agent-session">
        <SessionLink :session="row.current" />
        <span
          v-if="row.sessions > 1" class="agent-title" data-test="assignment-renewed"
          :title="t('agent.table.renewedTitle', { n: row.sessions - 1 })"
        >{{ t('agent.table.renewed', { n: row.sessions }) }}</span>
      </span>
      <span v-else class="agent-none">{{ t('agent.table.none') }}</span>
      <span v-if="row.due" class="agent-title" data-test="assignment-due">{{ t('agent.table.due') }}</span>
    </template>
    <template #cell-cost="{ row }">{{ usd(row.cost_usd) }}</template>
  </BaseTable>
</template>
