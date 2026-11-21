<script setup lang="ts">
// A board's description, folded to a few lines (to one, with `line`: the header's) until the reader asks for the rest; the fold is the CSS's. A short one has no button.
const props = defineProps<{ text: string; line?: boolean }>();
const { t } = useI18n();
const open = ref(false);
const limit = computed(() => (props.line ? 100 : 160));   // below it the text fits the folded lines
const long = computed(() => props.text.length > limit.value || props.text.includes("\n"));
</script>

<template>
  <div v-if="text" class="board-description" :data-line="line || undefined">
    <p class="board-description__text" :data-open="open || undefined" data-test="board-description">{{ text }}</p>
    <button v-if="long" type="button" class="board-description__toggle" :aria-expanded="open" data-test="board-description-toggle" @click="open = !open">{{ open ? t('board.description.less') : t('board.description.more') }}</button>
  </div>
</template>
