<script setup lang="ts">
// A card's delay in a stacked bar, of the cost's shape: the work, the jobs, the Director's wait, the system, and the delay the brick
// says. Presenter of one prop: the brick's `lead` (none for a card that failed: nothing is drawn).
import type { CardLead } from "../../utils/cardTime";

const tongue = useTongue();
const props = defineProps<{ split: CardLead | null }>();
const time = computed(() => cardTimeSplit(props.split, tongue.value));
</script>

<template>
  <div v-if="time" data-test="time-bar">
    <p class="rail-cost__total"><b class="num" data-test="time-total">{{ time.total }}</b></p>
    <CardStackBar name="time" :aria="time.aria" :parts="time.parts.map((p) => ({ part: p.part, label: p.label, value: p.value, grow: p.seconds, title: `${p.label} ${p.value}` }))" />
  </div>
</template>
