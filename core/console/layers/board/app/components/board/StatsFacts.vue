<script setup lang="ts">
// What a board has cost and delivered, as facts: the cost by window, the mean per finished card, the median delivery and the failure
// rate over 30 days, the cards by outcome. The brick computed them (`boardStatsFacts` words them). When the board sets targets (ADR 0078), under them
// « Par type »: a block per type, its median cost and lead stacked, each beside its target, a median over it marked (a table would cut at the rail's width). Presenter.
import type { BoardStats } from "../../utils/boards";

const props = defineProps<{ stats: BoardStats | null }>();
const { t } = useI18n();
const tongue = useTongue();
const facts = computed(() => (props.stats ? boardStatsFacts(props.stats, tongue.value) : []));
const types = computed(() => boardTargetRows(props.stats?.by_type ?? [], tongue.value));
</script>

<template>
  <template v-if="stats">
    <BaseFacts :facts="facts" data-test="board-stats" />
    <ul v-if="types.length" class="board-types" data-test="board-stats-types">
      <li v-for="row in types" :key="row.type">
        <b>{{ row.label }}</b>
        <span class="board-types__row"><small>{{ t('board.stats.typeCost') }}</small><span :data-miss="row.cost.miss ? '' : undefined" :title="row.cost.title || undefined" class="num">{{ row.cost.text }}</span></span>
        <span class="board-types__row"><small>{{ t('board.stats.typeLead') }}</small><span :data-miss="row.lead.miss ? '' : undefined" :title="row.lead.title || undefined" class="num">{{ row.lead.text }}</span></span>
      </li>
    </ul>
  </template>
  <p v-else class="board-none" data-test="board-stats-none">{{ t('board.stats.none') }}</p>
</template>
