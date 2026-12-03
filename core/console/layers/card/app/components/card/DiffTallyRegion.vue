<script setup lang="ts">
// The Diff's line in the course's frieze, as a region (ADR 0104 D3): the repositories without a base, as a warning, then the number of files (`12`), as many as are seen once some are
// (`3/12`), and when all are, `12/12` with a tick and the words « Tout vu », never the colour alone. It holds nothing to press: it lives in the line's button (a tab). It reads what the
// Diff tab's region reads, under the same key, and the files seen the tab marks.
const props = defineProps<{ card: string }>();
const { t } = useI18n();
const { files, warned, seenCount, all } = useCardDiffTally(() => props.card);
</script>

<template>
  <span v-if="warned" class="card-line__warn num" role="img" :aria-label="t('card.course.diffWarn', { n: warned }, warned)" :title="t('card.course.diffWarn', { n: warned }, warned)" data-test="card-course-diff-warn"><UIcon name="i-lucide-triangle-alert" />{{ warned }}</span>
  <span
    v-if="files != null" class="card-line__meta num" :data-done="all || undefined" :title="seenCount ? t('card.course.diffProgress', { seen: seenCount, n: files }, seenCount) : undefined" data-test="card-diff-tally"
  >{{ seenCount ? `${seenCount}/${files}` : files }}</span>
  <span v-if="all" class="card-line__seen" role="img" :aria-label="t('card.course.diffSeenAll')" data-test="card-diff-seen-all"><UIcon name="i-lucide-check" aria-hidden="true" /><span>{{ t("card.course.diffSeen") }}</span></span>
</template>
