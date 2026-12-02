<script setup lang="ts">
// A server's calls by day: one stacked bar a day, the successes under the failures, each as tall as its share of the busiest day, a tooltip a day, a
// dashed line at the day the per-tool detail starts (`since`, empty: none yet) and an axis of three dates (first, middle, last day) and a legend with icons. Presenter; used by the server's page alone.
// The brick cuts the days at the ledger's midnight (UTC): the bars are named, and `since` and today read, in that same zone, so that no line falls a day aside.
import { dayLabel, dayOf } from "../../../../../app/utils/format.ts";
import type { ConnectorDay } from "../../utils/agentConnectors.ts";

const props = defineProps<{ days: readonly ConnectorDay[]; since: string; now: number }>();
const { t } = useI18n();
const tongue = useTongue();
const zone = ref("UTC");   // the zone the brick cut the days in, not the reader's
const calls = (ok: number, ko: number) => t("agent.connector.page.dayCalls", { ok, ko });
const top = computed(() => Math.max(0, ...props.days.map((d) => d.ok + d.ko)));
const startDay = computed(() => dayOf(props.since, zone.value));
const bars = computed(() => props.days.map((d) => ({
  ...d, ok_share: top.value ? d.ok / top.value : 0, ko_share: top.value ? d.ko / top.value : 0,
  title: `${dayLabel(d.day, props.now, zone.value, tongue.value)} : ${calls(d.ok, d.ko)}`, since: !!startDay.value && d.day === startDay.value,
})));
const axis = computed(() => [0, Math.floor((props.days.length - 1) / 2), props.days.length - 1].filter((i, n, a) => props.days[i] && a.indexOf(i) === n)
  .map((i) => ({ day: props.days[i]!.day, text: dayLabel(props.days[i]!.day, props.now, zone.value, tongue.value) })));
const label = computed(() => t("agent.connector.page.daysLabel", { n: props.days.length, ok: props.days.reduce((n, d) => n + d.ok, 0), ko: props.days.reduce((n, d) => n + d.ko, 0) }));
</script>

<template>
  <div class="days">
    <ol class="days__plot" role="img" :aria-label="label">
      <li v-for="b in bars" :key="b.day" class="days__bar" :style="{ '--sk-ok': b.ok_share, '--sk-ko': b.ko_share }" :title="b.title" :data-since="b.since || undefined" data-test="day">
        <span class="days__stack"><i class="days__ko" /><i class="days__ok" /></span>
      </li>
    </ol>
    <div class="days__axis" aria-hidden="true" data-test="days-axis"><span v-for="a in axis" :key="a.day">{{ a.text }}</span></div>
    <div class="days__legend" data-test="days-legend">
      <span class="days__key" data-kind="ok"><UIcon name="i-lucide-check" class="icon-s" aria-hidden="true" />{{ t("agent.connector.page.legendOk") }}</span>
      <span class="days__key" data-kind="ko"><UIcon name="i-lucide-x" class="icon-s" aria-hidden="true" />{{ t("agent.connector.page.legendKo") }}</span>
      <span v-if="startDay" class="days__key" data-kind="since"><i class="days__dash" aria-hidden="true" />{{ t("agent.connector.page.legendSince") }}</span>
    </div>
  </div>
</template>
