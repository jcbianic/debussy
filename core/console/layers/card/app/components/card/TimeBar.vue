<script setup lang="ts">
// Same shape as the cost's bar. Presenter: when the brick has no `lead` (a card that failed), `why` says the time is absent, never a hole or a 0.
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
