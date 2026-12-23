<script setup lang="ts">
// The cards of one family in a column: its mother, when her state is there, then her sub-cards, within the edge of the family's tone. Who the family is, the band
// above the columns says once (BaseSplitBand); each sub-card says its mother's number itself (BaseCardTile).
import type { SplitGroup } from "../../utils/split";
import type { PlacedCard } from "../../utils/tile";

const props = defineProps<{ group: SplitGroup; total?: number; tone: "family" | "family-2" }>();
const { t } = useI18n();
const cards = computed(() => {
  const mother = (p: PlacedCard) => p.card.id === props.group.parent;
  return [...props.group.cards.filter(mother), ...props.group.cards.filter((p) => !mother(p))];
});
defineSlots<{ default(props: { placed: PlacedCard }): unknown }>();
</script>

<template>
  <section class="splitgroup" :data-tone="tone" :aria-label="t('shell.split.groupAria', { parent: group.parent, here: group.here, total: total ?? group.here })" data-test="split-group">
    <template v-for="p in cards" :key="p.card.id"><slot :placed="p" /></template>
  </section>
</template>
