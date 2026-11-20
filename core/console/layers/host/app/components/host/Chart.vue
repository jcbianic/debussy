<script setup lang="ts">
// The machine's history: a line per measure, in % used from 0 to 100, over the whole period (BaseLineChart). A line stops at a gap
// (utils/host.ts, `hostSeries`). The period is chosen above it (v-model).
import type { HostHistoryView, HostPeriod } from "../../utils/host";

const props = defineProps<{ history: HostHistoryView }>();
const period = defineModel<HostPeriod>({ required: true });
const { zone } = useFormat();
const series = computed(() => hostSeries(props.history.points));
</script>

<template>
  <section class="host-history" data-test="host-history">
    <div class="host-history__bar">
      <h2>Historique</h2>
      <BaseSegmented v-model="period" :options="HOST_PERIODS" label="Période de l'historique" />
    </div>
    <p class="host-history__status" role="status" data-test="host-history-status">{{ hostHistoryStatus(history, zone) }}</p>
    <BaseLineChart v-if="history.points.length" :start="history.start" :end="history.end" :series="series" unit="de 0 à 100 % utilisé"
                   label="Historique de la machine : CPU, mémoire, swap et disque, en pourcentage utilisé" />
  </section>
</template>
