<script setup lang="ts">
// The agents of each post an agent holds, compared on the post's assignments (ADR 0042, D9, D10): an agent per row, its versions under it,
// each with its part of the post, its assignments, how the finished ones ended, and over them the mean of their cost (their tree's,
// delegations included), of their duration (the time a run of their tree went) and of the Director's interventions; every mean is shown
// with the number it is taken on. The brick tallies; this only shows, the agent of the page put forward.
import type { ComparedRow, PostComparison } from "../../utils/assignments";

defineProps<{ comparisons: PostComparison[]; agent: string }>();
const { t } = useI18n();
const tongue = useTongue();
const { lasting } = useFormat();
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "label", label: t("agent.col.agent") }, { id: "share", label: t("agent.col.share"), class: "num" }, { id: "assignments", label: t("agent.col.assignments"), class: "num" },
  { id: "outcomes", label: t("agent.col.outcome") }, { id: "cost", label: t("agent.col.meanCost"), class: "num" }, { id: "work", label: t("agent.col.meanDuration"), class: "num" },
  { id: "interventions", label: t("agent.col.interventions"), class: "num" },
]);
const rowAttrs = (r: ComparedRow) => ({ "data-test": "agent-compared", "data-version": r.version || undefined });
</script>

<template>
  <section v-for="p in comparisons" :key="`${p.scope}-${p.post}`" class="agent-post" data-test="agent-comparison">
    <h2>{{ p.post }} <span class="agent-title">{{ p.scope_name }}</span></h2>
    <BaseTable :rows="comparedRows(p)" :columns="COLUMNS" :row-key="(r) => r.key" :row-attrs="rowAttrs">
      <template #cell-label="{ row }">
        <span :class="row.version ? 'agent-version' : 'agent-name'">{{ row.label }}</span>
        <BasePill v-if="!row.version && row.agent === agent" tone="active">{{ $t('agent.comparison.thisAgent') }}</BasePill>
      </template>
      <template #cell-share="{ row }">{{ row.version ? "" : `${row.share} %` }}</template>
      <template #cell-assignments="{ row }">{{ row.assignments }} <span class="agent-count">{{ $t('agent.comparison.finished', { n: row.finished }) }}</span></template>
      <template #cell-outcomes="{ row }">{{ comparedOutcomes(row.outcomes, tongue) }}</template>
      <template #cell-cost="{ row }">
        <template v-if="row.finished">{{ usd(row.cost_usd) }} <span class="agent-count">{{ $t('agent.comparison.over', { n: row.finished }) }}</span></template>
        <span v-else class="agent-none">—</span>
      </template>
      <template #cell-work="{ row }">
        <template v-if="row.finished">{{ lasting(row.work_s) }} <span class="agent-count">{{ $t('agent.comparison.over', { n: row.finished }) }}</span></template>
        <span v-else class="agent-none">—</span>
      </template>
      <template #cell-interventions="{ row }">
        <template v-if="row.finished">{{ row.interventions }} <span class="agent-count">{{ $t('agent.comparison.over', { n: row.finished }) }}</span></template>
        <span v-else class="agent-none">—</span>
      </template>
    </BaseTable>
  </section>
</template>
