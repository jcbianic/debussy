<script setup lang="ts">
defineProps<{ line: number; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
</script>

<template>
  <button v-if="line && linked" type="button" class="board-reveal num" :title="t('board.settings.lineTitle', { line })" data-test="board-setting-reveal" @click.stop="$emit('reveal', line)">{{ t("board.settings.lineShort", { line }) }}</button>
  <span v-else-if="line" class="board-reveal num">{{ t("board.settings.lineShort", { line }) }}</span>
</template>
