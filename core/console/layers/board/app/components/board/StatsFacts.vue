<script setup lang="ts">
// What a board has cost and delivered, as facts: the cost by window, the mean per finished card, the median delivery and the failure
// rate over 30 days, the cards by outcome. The brick computed them (`boardStatsFacts` words them). When the board sets targets (ADR 0077), under them
// « Par type »: each type's median cost and lead beside its target, a median over it marked. Presenter.
import type { BoardStats } from "../../utils/boards";

const props = defineProps<{ stats: BoardStats | null }>();
const facts = computed(() => (props.stats ? boardStatsFacts(props.stats) : []));
const types = computed(() => boardTargetRows(props.stats?.by_type ?? []));
const columns: TableColumn[] = [{ id: "label", label: "Type" }, { id: "cost", label: "Coût médian", align: "end" }, { id: "lead", label: "Délai médian", align: "end" }];
</script>

<template>
  <template v-if="stats">
    <BaseFacts :facts="facts" data-test="board-stats" />
    <BaseTable v-if="types.length" :rows="types" :columns="columns" :row-key="(r) => r.type" data-test="board-stats-types">
      <template #cell-cost="{ row }"><span :data-miss="row.cost.miss ? '' : undefined" :title="row.cost.title || undefined">{{ row.cost.text }}</span></template>
      <template #cell-lead="{ row }"><span :data-miss="row.lead.miss ? '' : undefined" :title="row.lead.title || undefined">{{ row.lead.text }}</span></template>
    </BaseTable>
  </template>
  <p v-else class="board-none" data-test="board-stats-none">Chiffres pas encore lus.</p>
</template>
