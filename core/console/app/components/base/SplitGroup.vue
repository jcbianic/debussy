<script setup lang="ts">
import type { CardSplit, SplitGroup } from "../../utils/split";
import type { PlacedCard } from "../../utils/tile";

const props = defineProps<{ group: SplitGroup; split?: CardSplit; to: string; tone: "family" | "family-2" }>();
const { t } = useI18n();
const mother = computed(() => props.group.cards.find((p) => p.card.id === props.group.parent));
const subs = computed(() => props.group.cards.filter((p) => p.card.id !== props.group.parent));
const ghostLabel = computed(() => {
  const who = t("shell.split.motherNo", { parent: props.group.parent });
  const s = props.split;
  return s ? t("shell.split.ghost", { who, title: s.title, count: t("shell.split.progress", { n: s.done, total: s.total }) }) : who;
});
const total = computed(() => props.split?.total ?? props.group.here);
defineSlots<{ default(props: { placed: PlacedCard }): unknown }>();
</script>

<template>
  <section class="splitgroup" :data-tone="tone" :aria-label="t('shell.split.groupAria', { parent: group.parent, here: group.here, total })" data-test="split-group">
    <header class="splitgroup__head">
      <span class="num" data-test="split-group-parent">{{ t('shell.split.number', { n: group.parent }) }}</span>
      <span class="splitgroup__here num" data-test="split-here">{{ t('shell.split.here', { here: group.here, total }) }}</span>
    </header>
    <slot v-if="mother" :placed="mother" />
    <NuxtLink v-else :to="to" class="splitgroup__ghost" :title="split?.title" :aria-label="ghostLabel" data-test="split-ghost">
      <span class="splitgroup__ghost-label"><UIcon name="i-lucide-git-fork" class="icon-s" />{{ t('shell.split.motherLabel') }} <span class="num">{{ t('shell.split.number', { n: group.parent }) }}</span></span>
      <span v-if="split" class="splitgroup__ghost-count num" data-test="split-ghost-count">{{ split.done }}/{{ split.total }}</span>
    </NuxtLink>
    <template v-for="p in subs" :key="p.card.id"><slot :placed="p" /></template>
  </section>
</template>
