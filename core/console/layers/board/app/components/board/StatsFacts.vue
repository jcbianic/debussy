<script setup lang="ts">
import type { BoardStats } from "../../utils/boardStats";

const props = defineProps<{ stats: BoardStats | null }>();
const { t } = useI18n();
const tongue = useTongue();
const facts = computed(() => (props.stats ? boardStatsFacts(props.stats, tongue.value) : []));
</script>

<template>
  <template v-if="stats">
    <BaseFacts :facts="facts" data-test="board-stats" />
    <BoardStatsTypes :types="stats.by_type" :board="stats.board" />
  </template>
  <p v-else class="board-none" data-test="board-stats-none">{{ t('board.stats.none') }}</p>
</template>
