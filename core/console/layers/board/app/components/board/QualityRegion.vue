<script setup lang="ts">
const props = defineProps<{ board: string }>();
const { t } = useI18n();
const open = ref(false);
const quality = useBoardQuality(computed(() => props.board), open);
</script>

<template>
  <BaseFold v-model:open="open" name="board-page-quality" :title="t('board.page.quality')" icon="i-lucide-trending-up">
    <BoardQuality :trend="quality.trend.value" @pick="quality.pick" />
  </BaseFold>
</template>
