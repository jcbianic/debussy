<script setup lang="ts">
// The card's time and the figures its timeline gives: its delay in a bar, then its runs, its sessions, the Director's interventions.
// Presenter: the timeline is read by the page once the section is open.
import type { CardTimelineView } from "../../utils/cardTimeline";

const tongue = useTongue();
const { t } = useI18n();
const props = defineProps<{ timeline: CardTimelineView | null }>();
const facts = computed(() => (props.timeline ? cardRailMetrics(props.timeline, tongue.value) : []));
</script>

<template>
  <template v-if="timeline">
    <CardTimeBar :split="timeline.lead ?? null" />
    <BaseFacts :facts="facts" data-test="rail-metrics" />
  </template>
  <p v-else class="rail-note" data-test="rail-metrics-wait">{{ t("card.metrics.reading") }}</p>
</template>
