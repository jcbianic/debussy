<script setup lang="ts">
// The drawing is decorative: a list below it says each day to a screen reader.
import type { DayFigure } from "../../utils/usageFigures.ts";
import { usageHours, usageScale } from "../../utils/usageFigures.ts";
const props = defineProps<{ days: readonly DayFigure[]; since: string | null; from: string; to: string; label: string }>();
const { t, locale } = useI18n();
const date = computed(() => new Intl.DateTimeFormat(locale.value, { timeZone: "UTC", weekday: "long", day: "numeric", month: "long" }));   // one for all the days: it costs more to make than to use
const long = (iso: string) => date.value.format(new Date(`${iso}T00:00:00Z`));
const shares = computed(() => usageScale(props.days.map((d) => d.active_ms)));
const greatest = computed(() => shares.value.indexOf(1));
const columns = computed(() => props.days.map((d, n) => {
  const before = props.since !== null && d.day < props.since;
  const text = before ? t("usage.beforeTrace") : t("usage.byDayTip", { active: usageHours(d.active_ms), events: d.events });
  return { day: d.day, share: shares.value[n]!, kind: before ? "before" : d.active_ms > 0 ? (n === greatest.value ? "full" : "col") : "zero", title: `${long(d.day)} · ${text}`, text };
}));
const top = computed(() => (greatest.value < 0 ? null : { text: usageHours(props.days[greatest.value]!.active_ms), at: (greatest.value + 0.5) / props.days.length }));
</script>

<template>
  <div class="usage-days">
    <div class="usage-days__plot" role="img" :aria-label="label" :style="{ '--sk-gap': days.length > 20 ? '2px' : '4px' }">
      <span v-if="top" class="usage-days__top num" :style="{ '--sk-at': top.at }">{{ top.text }}</span>
      <i v-for="c in columns" :key="c.day" class="usage-days__col" :data-kind="c.kind" :style="{ '--sk-bar': c.share }" :title="c.title" data-test="usage-day" />
    </div>
    <ol class="usage-days__sr"><li v-for="c in columns" :key="c.day">{{ long(c.day) }} : {{ c.text }}</li></ol>
    <div class="usage-days__axis" aria-hidden="true"><span>{{ from }}</span><span>{{ to }}</span></div>
  </div>
</template>
