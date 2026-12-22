<script setup lang="ts">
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
