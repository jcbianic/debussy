<script setup lang="ts">
// The machine's history: a line per measure, in % used from 0 to 100, over the whole period (BaseLineChart). A line stops at a gap
// (utils/host.ts, `hostSeries`). Under it, the temperatures in °C (or a Mac's pressure from 0 to 4) in a chart of their own, never on the
// percentages' scale (`hostThermalSeries`). The period is chosen above it (v-model).
import type { HostHistoryView, HostPeriod } from "../../utils/host";

const props = defineProps<{ history: HostHistoryView }>();
const period = defineModel<HostPeriod>({ required: true });
const { zone } = useFormat();
const { t } = useI18n();
const tongue = useTongue();
const series = computed(() => hostSeries(props.history.points, tongue.value));
const thermal = computed(() => hostThermalSeries(props.history.points, tongue.value));
const periods = computed(() => HOST_PERIODS.map((p) => ({ id: p.id, label: tongue.value.label(p.label) })));
</script>

<template>
  <section class="host-history" data-test="host-history">
    <div class="host-history__bar">
      <h2>{{ t("host.history") }}</h2>
      <BaseSegmented v-model="period" :options="periods" :label="t('host.historyPeriod')" />
    </div>
    <p class="host-history__status" role="status" data-test="host-history-status">{{ hostHistoryStatus(history, zone, tongue) }}</p>
    <BaseLineChart v-if="history.points.length" :start="history.start" :end="history.end" :series="series" :unit="t('host.unit')"
                   :label="t('host.chartLabel')" />
    <BaseLineChart v-if="thermal" :start="history.start" :end="history.end" :series="thermal.series" :max="thermal.max" :grid="thermal.grid"
                   :unit="thermal.max === 4 ? t('host.thermal.chart.unitPressure') : t('host.thermal.chart.unitCelsius')"
                   :label="thermal.max === 4 ? t('host.thermal.chart.labelPressure') : t('host.thermal.chart.labelCelsius')" data-test="host-history-thermal" />
  </section>
</template>
