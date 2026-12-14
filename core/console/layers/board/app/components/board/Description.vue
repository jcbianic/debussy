<script setup lang="ts">
// A board's description, folded to a few lines (to one, with `line`: the header's; `limit` is the length from which it folds, for a narrow place) until the reader asks for the rest; the fold is the CSS's. A short one has no button.
const props = defineProps<{ text: string; line?: boolean; limit?: number }>();
const { t } = useI18n();
const open = ref(false);
const limit = computed(() => props.limit ?? (props.line ? 100 : 160));   // below it the text fits the folded lines; a narrow cell says its own
const long = computed(() => props.text.length > limit.value || props.text.includes("\n"));
</script>

<template>
  <div v-if="text" class="board-description" :data-line="line || undefined">
    <p class="board-description__text" :data-open="open || undefined" data-test="board-description">{{ text }}</p>
    <button v-if="long" type="button" class="board-description__toggle" :aria-expanded="open" data-test="board-description-toggle" @click="open = !open">{{ open ? t('board.description.less') : t('board.description.more') }}</button>
  </div>
</template>
