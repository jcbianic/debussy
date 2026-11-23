<script setup lang="ts">
// A parent card's band, above the columns, from the first column of her split to the last (ADR 0069; its place is the board's, utils/split.ts's
// `splitRows`): « carte mère n », her title linked to her page (`to`, the page's), the bar of her sub-cards, how many ended, and a pill
// when some wait for the Director. `tone` is the colour its row gives (`family`, `family-2`). The brick computes the counts.
import type { CardSplit } from "../../utils/split";

defineProps<{ split: CardSplit; to: string; tone: "family" | "family-2" }>();
</script>

<template>
  <section class="splitband" :data-tone="tone" :aria-label="$t('shell.split.mother', { parent: split.parent })" data-test="split-band">
    <div class="splitband__lead">
      <span class="splitband__tag" data-test="split-tag">{{ $t('shell.split.mother', { parent: split.parent }) }}</span>
      <NuxtLink :to="to" class="splitband__title" :title="split.title" data-test="split-title">{{ split.title }}</NuxtLink>
      <span class="splitband__progress">
        <BaseSplitBar :cards="split.cards" />
        <span class="num" :title="$t('shell.split.progress', { n: split.done, total: split.total })" :aria-label="$t('shell.split.progress', { n: split.done, total: split.total })" data-test="split-count">{{ $t('shell.split.progressShort', { n: split.done, total: split.total }) }}</span>
      </span>
      <span v-if="split.waiting > 0" class="splitband__pill" data-test="split-waiting">{{ $t('shell.split.waiting', { n: split.waiting }) }}</span>
    </div>
  </section>
</template>
