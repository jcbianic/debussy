<script setup lang="ts">
// The machine's temperatures in the Machine tab, apart from the measures' gauges: a row per component (its label, its °C, its level in words),
// or on a Mac the thermal pressure in words. Never a share nor a gauge; nothing when the machine says no temperature.
import type { HostView } from "../../utils/host";

const tongue = useTongue();
defineProps<{ thermal: HostView["thermal"] }>();
</script>

<template>
  <ul v-if="thermal" class="host-thermal" data-test="host-thermal">
    <li v-for="r in hostThermalRows(thermal, tongue)" :key="r.key" class="host-thermal__row" :data-tone="hostTone(r.level)" :data-test="`host-thermal-${r.key}`">
      <span class="host-thermal__name">{{ r.name }}</span>
      <span class="host-thermal__value num">{{ r.value }}</span>
      <BasePill :tone="hostTone(r.level)">{{ r.words }}</BasePill>
    </li>
  </ul>
</template>
