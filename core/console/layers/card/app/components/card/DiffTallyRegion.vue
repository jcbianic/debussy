<script setup lang="ts">
// The Diff's line in the course's frieze, as a region (ADR 0104 D3): the repositories without a base, as a warning, then the number of files. It holds nothing to press: it lives in the line's
// button (a tab). It reads what the Diff tab's region reads, under the same key.
const props = defineProps<{ card: string }>();
const { t } = useI18n();
const { files, warned } = useCardDiffTally(() => props.card);
</script>

<template>
  <span v-if="warned" class="card-line__warn num" role="img" :aria-label="t('card.course.diffWarn', { n: warned }, warned)" :title="t('card.course.diffWarn', { n: warned }, warned)" data-test="card-course-diff-warn"><UIcon name="i-lucide-triangle-alert" />{{ warned }}</span>
  <span v-if="files != null" class="card-line__meta num" data-test="card-diff-tally">{{ files }}</span>
</template>
