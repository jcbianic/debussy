<script setup lang="ts">
// a measure the machine does not report has no gauge, never a zero
import type { HostView } from "../../utils/host";

const tongue = useTongue();
defineProps<{ host: HostView }>();
</script>

<template>
  <ul class="host-measures" data-test="host-measures">
    <li v-for="m in host.measures" :key="m.key" class="host-measure" :data-test="`host-measure-${m.key}`">
      <BaseGauge :value="m.pct / 100" :tone="hostTone(m.level)" :label="hostPct(m.pct)" :caption="tongue.label(HOST_LABELS[m.key])" />
      <p class="host-measure__detail">{{ hostDetail(host, m.key, tongue) }}</p>
    </li>
  </ul>
</template>
