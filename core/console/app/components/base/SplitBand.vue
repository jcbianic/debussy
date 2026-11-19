<script setup lang="ts">
// A parent card's band, above the columns, from the first column of her split to the last (ADR 0068; its place is the board's, utils/split.ts's
// `splitRows`): « carte mère n », her title linked to her page (`to`, the page's), the bar of her sub-cards, how many ended, and a pill
// when some wait for the Director. `tone` is the colour its row gives (`family`, `family-2`); `open`, a frame left open below, for the
// group that continues it. The brick computes the counts.
import type { CardSplit } from "../../utils/split";

defineProps<{ split: CardSplit; to: string; tone: "family" | "family-2"; open?: boolean }>();
</script>

<template>
  <section class="splitband" :data-tone="tone" :data-open="open || undefined" :aria-label="`Carte mère ${split.parent}`" data-test="split-band">
    <div class="splitband__lead">
      <span class="splitband__tag" data-test="split-tag">Carte mère {{ split.parent }}</span>
      <NuxtLink :to="to" class="splitband__title" :title="split.title" data-test="split-title">{{ split.title }}</NuxtLink>
      <span class="splitband__progress">
        <BaseSplitBar :cards="split.cards" />
        <span class="num" data-test="split-count">{{ split.done }} {{ split.done > 1 ? "terminées" : "terminée" }} sur {{ split.total }}</span>
      </span>
      <span v-if="split.waiting > 0" class="splitband__pill" data-test="split-waiting">{{ split.waiting }} {{ split.waiting > 1 ? "vous attendent" : "vous attend" }}</span>
    </div>
  </section>
</template>
