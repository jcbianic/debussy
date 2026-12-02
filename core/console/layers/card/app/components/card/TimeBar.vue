<script setup lang="ts">
// A card's delay in a stacked bar, of the cost's shape: the work, the jobs, the Director's wait, the system, and the delay the brick
// says. Presenter: the brick's `lead` and, when there is none (a card that failed), `why`: the time is said absent with its reason, never a hole or a 0.
import { cardTimeAbsent, cardTimeSplit, type CardLead } from "../../utils/cardTime.ts";

const tongue = useTongue();
const props = defineProps<{ split: CardLead | null; why?: "" | "failed" }>();
const time = computed(() => cardTimeSplit(props.split, tongue.value));
</script>

<template>
  <div v-if="time" data-test="time-bar">
    <p class="rail-cost__total"><b class="num" data-test="time-total">{{ time.total }}</b></p>
    <CardStackBar name="time" :aria="time.aria" :parts="time.parts.map((p) => ({ part: p.part, label: p.label, value: p.value, grow: p.seconds, title: `${p.label} ${p.value}` }))" />
  </div>
  <p v-else class="rail-note" data-test="time-absent">{{ cardTimeAbsent(why ?? "", tongue) }}</p>
</template>
