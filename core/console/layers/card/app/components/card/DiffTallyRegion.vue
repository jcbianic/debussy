<script setup lang="ts">
// Region (ADR 0104 D3): it holds nothing to press, it lives in the line's button (a tab). It reads what the Diff tab's region reads, under the same key. Never the colour alone: a tick and « Tout vu » when all files are seen.
const props = defineProps<{ card: string }>();
const { t } = useI18n();
const { files, awaited, warned, seenCount, all } = useCardDiffTally(() => props.card);
</script>

<template>
  <span v-if="warned" class="card-line__warn num" role="img" :aria-label="t('card.course.diffWarn', { n: warned }, warned)" :title="t('card.course.diffWarn', { n: warned }, warned)" data-test="card-course-diff-warn"><UIcon name="i-lucide-triangle-alert" />{{ warned }}</span>
  <span
    v-if="files != null || awaited" class="card-line__meta num" :data-done="all || undefined" :title="seenCount ? t('card.course.diffProgress', { seen: seenCount, n: files }, seenCount) : undefined" data-test="card-diff-tally"
  >{{ files == null ? "–" : warned && !files ? "—" : seenCount ? `${seenCount}/${files}` : files }}</span>
  <span v-if="all" class="card-line__seen" role="img" :aria-label="t('card.course.diffSeenAll')" data-test="card-diff-seen-all"><UIcon name="i-lucide-check" aria-hidden="true" /><span>{{ t("card.course.diffSeen") }}</span></span>
</template>
