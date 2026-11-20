<script setup lang="ts">
// A card's measure (ADR 0070): its seven metrics, each read two ways, what the card changed and where the repository stands; a reading
// the measure does not give is « absente », never 0. Presenter: the measure comes with the card.
import type { CardMeasureRow } from "../../utils/cards";

const props = defineProps<{ rows: readonly CardMeasureRow[] }>();
const facts = computed(() => cardQualityRows(props.rows).flatMap((r) => [{ label: `${r.label} · carte`, value: r.card }, { label: `${r.label} · dépôt`, value: r.repo }]));
</script>

<template>
  <BaseFacts :facts="facts" data-test="rail-quality" />
</template>
