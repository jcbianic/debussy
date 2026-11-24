<script setup lang="ts">
// A parent card's band, above the columns, from the first column of her split to the last (ADR 0069; its place is the board's, utils/split.ts's
// `splitRows`): « carte mère n », her title linked to her page (`to`, the page's), the bar of her sub-cards, how many ended, and a pill
// when some wait for the Director. Her button (`folded`, `fold`) says whether her sub-cards are folded to a line and asks the page to flip it; the page keeps the order. `tone` is the colour its row gives (`family`, `family-2`). The brick computes the counts.
import type { CardSplit } from "../../utils/split";

const props = defineProps<{ split: CardSplit; to: string; tone: "family" | "family-2"; folded?: boolean }>();
defineEmits<{ fold: [] }>();
const { t } = useI18n();
const label = computed(() => (props.folded ? t("shell.split.unfold", { parent: props.split.parent }) : t("shell.split.fold", { parent: props.split.parent })));
const short = computed(() => (props.folded ? t("shell.split.unfoldShort") : t("shell.split.foldShort")));
</script>

<template>
  <section class="splitband" :data-tone="tone" :aria-label="$t('shell.split.mother', { parent: split.parent })" data-test="split-band">
    <div class="splitband__lead">
      <span class="splitband__tag" data-test="split-tag">{{ $t('shell.split.mother', { parent: split.parent }) }}</span>
      <NuxtLink :to="to" class="splitband__title" :title="split.title" data-test="split-title">{{ split.title }}</NuxtLink>
      <button type="button" class="splitband__fold" :aria-expanded="!folded" :aria-label="label" :title="label" data-test="split-fold" @click="$emit('fold')">
        <UIcon :name="folded ? 'i-lucide-unfold-vertical' : 'i-lucide-fold-vertical'" class="icon-s" /><span aria-hidden="true">{{ short }}</span>
      </button>
      <span class="splitband__progress">
        <BaseSplitBar :cards="split.cards" />
        <span class="num" :title="$t('shell.split.progress', { n: split.done, total: split.total })" :aria-label="$t('shell.split.progress', { n: split.done, total: split.total })" data-test="split-count">{{ $t('shell.split.progressShort', { n: split.done, total: split.total }) }}</span>
      </span>
      <span v-if="split.waiting > 0" class="splitband__pill" data-test="split-waiting">{{ $t('shell.split.waiting', { n: split.waiting }) }}</span>
    </div>
  </section>
</template>
