<script setup lang="ts">
// What a board has cost and delivered, as facts: the cost by window, the mean per finished card, the median delivery and the failure
// rate over 30 days, the cards by outcome. The brick computed them (`boardStatsFacts` words them). Under them « Par type » (ADR 0078): a block per
// type, its cost and its lead each with their median, their range and a point per card. Presenter.
import type { BoardStats } from "../../utils/boardStats";

const props = defineProps<{ stats: BoardStats | null }>();
const { t } = useI18n();
const tongue = useTongue();
const facts = computed(() => (props.stats ? boardStatsFacts(props.stats, tongue.value) : []));
</script>

<template>
  <template v-if="stats">
    <BaseFacts :facts="facts" data-test="board-stats" />
    <BoardStatsTypes :types="stats.by_type" />
  </template>
  <p v-else class="board-none" data-test="board-stats-none">{{ t('board.stats.none') }}</p>
</template>
