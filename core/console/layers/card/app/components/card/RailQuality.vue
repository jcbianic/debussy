<script setup lang="ts">
// A card's measure (ADR 0070): its eight metrics, each read two ways, what the card changed and where the repository stands; a reading
// the measure does not give is « absente », never 0. Presenter: the measure comes with the card.
import type { CardMeasureRow } from "../../utils/cardRail";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ rows: readonly CardMeasureRow[] }>();
const facts = computed(() => cardQualityRows(props.rows, tongue.value).flatMap((r) => [{ label: t("card.quality.ofCard", { metric: r.label }), value: r.card }, { label: t("card.quality.ofRepository", { metric: r.label }), value: r.repo }]));
</script>

<template>
  <BaseFacts :facts="facts" data-test="rail-quality" />
</template>
