<script setup lang="ts">
// The card's figures its timeline gives: its work, the Director's wait, its runs, its sessions, his interventions. Presenter: the
// timeline is read by the page once the section is open.
import type { CardTimelineView } from "../../utils/cards";

const props = defineProps<{ timeline: CardTimelineView | null }>();
const facts = computed(() => (props.timeline ? cardRailMetrics(props.timeline) : []));
</script>

<template>
  <BaseFacts v-if="timeline" :facts="facts" data-test="rail-metrics" />
  <p v-else class="rail-note" data-test="rail-metrics-wait">Lecture de la chronologie…</p>
</template>
