<script setup lang="ts">
// A card's measure in the rail (ADR 0072): where it comes from, then « 8 métriques, dont N absentes » and a way to open the Metrics tab, which
// draws them. It lists no metric. A card never measured says so, with nothing to open. Presenter: the measure comes with the card.
import type { CardMeasure } from "../../utils/cardMeasure";

const { t } = useI18n();
const tongue = useTongue();
const { dayTime } = useFormat();
const props = defineProps<{ measure: CardMeasure | null }>();
const emit = defineEmits<{ open: [] }>();
const head = computed(() => (props.measure ? cardMeasureHead(props.measure, dayTime(props.measure.at), tongue.value) : ""));
const summary = computed(() => (props.measure ? cardMeasureSummary(props.measure, tongue.value) : ""));
</script>

<template>
  <div v-if="measure">
    <p data-test="rail-quality-head">{{ head }}</p>
    <p class="rail-note" data-test="rail-quality-summary">{{ summary }}</p>
    <button type="button" class="rail-list__open" data-test="rail-quality-open" @click="emit('open')">{{ t("card.measure.open") }}</button>
  </div>
  <p v-else class="rail-note" data-test="rail-quality-none">{{ t("card.measure.none") }}</p>
</template>
