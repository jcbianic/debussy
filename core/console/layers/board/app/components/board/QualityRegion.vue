<script setup lang="ts">
// The quality trend of a board, whole: its fold (« Qualité », read when it opens: `useBoardQuality`), the trend it draws (`BoardQuality`) and the card a point opens. Region (ADR 0104 D3): it takes the board's id and nothing else.
const props = defineProps<{ board: string }>();
const { t } = useI18n();
const open = ref(false);   // folded: the trend is read when it opens, not on every visit
const quality = useBoardQuality(computed(() => props.board), open);
</script>

<template>
  <BaseFold v-model:open="open" name="board-page-quality" :title="t('board.page.quality')" icon="i-lucide-trending-up">
    <BoardQuality :trend="quality.trend.value" @pick="(card) => navigateTo(cardPath({ id: Number(card) }))" />
  </BaseFold>
</template>
