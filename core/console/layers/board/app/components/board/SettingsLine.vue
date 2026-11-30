<script setup lang="ts">
// A place's line in the file, as a short chip « L4 »: a link into the editor while the editor shows this file (`linked`), the bare line otherwise; none for a place the file does not declare. Presenter.
defineProps<{ line: number; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
</script>

<template>
  <button v-if="line && linked" type="button" class="board-reveal num" :title="t('board.settings.lineTitle', { line })" data-test="board-setting-reveal" @click.stop="$emit('reveal', line)">{{ t("board.settings.lineShort", { line }) }}</button>
  <span v-else-if="line" class="board-reveal num">{{ t("board.settings.lineShort", { line }) }}</span>
</template>
