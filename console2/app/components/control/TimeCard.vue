<script setup lang="ts">
// Consommation par groupe dans le temps : barres empilées par jour (coût ou quota), selon « Regrouper par ». Répond à
// « un groupe dérive-t-il ? » ; la variation contre la période précédente et le geste (pause, plafond) sont dans la légende.
// `live` : la période et le jour d'aujourd'hui tirés de la consommation réelle du cœur ; sans lui, l'historique simulé. En réel, seul le coût
// existe (le quota par session n'est pas une mesure) et la pause ou le plafond d'un groupe ne sont pas pilotables : ni sélecteur, ni menu.
import type { HistRow } from "~/data/types";
import type { Period } from "~/utils/consumption";
const props = defineProps<{ live?: { p: Period<HistRow>; today: number } }>();
const { p: simP, groupBy, HIST_TODAY, labelOf, colorOf, pauseOf, capOf, all } = useControl();
const p = computed<Period<HistRow>>(() => props.live?.p ?? simP.value);
const today = computed(() => props.live?.today ?? HIST_TODAY);
const live = computed(() => !!props.live);
const costNote = computed(() => { const a = aggregate(p.value.cur); return `Coût connu pour ${a.costed} session${a.costed > 1 ? "s" : ""} sur ${a.n} : les autres n'y sont pas comptées.`; });
const metric = ref<"cost" | "quota">("cost");
const metricOptions = [{ value: "cost", label: "Coût" }, { value: "quota", label: "Quota" }];
const top = computed(() => groupHistory(p.value.cur, groupBy.value, { top: 6, metric: metric.value }));
const keys = computed(() => top.value.map((g) => g.key));
const val = (g: { cost: number; quota: number }) => g[metric.value];
const fmt = (n: number) => (metric.value === "cost" ? usd(n, 0) : nf(n) + " %");
const series = computed(() => top.value.map((g, i) => ({ key: g.key, name: labelOf(groupBy.value, g.key), color: colorOf(groupBy.value, g.key, i) })));
const cols = computed(() => dailySeries(p.value.cur, p.value.span, groupBy.value, metric.value, keys.value).map((c) => ({ label: dayLabel(c.day, today.value), vals: c.vals })));
const total = computed(() => top.value.reduce((a, g) => a + val(g), 0));
const prevOf = (key: string) => aggregate(p.value.prev.filter((s) => groupKey(s, groupBy.value) === key));
const dl = (g: { key: string; cost: number; quota: number }) => (p.value.hasPrev && g.key !== OTHERS ? delta(val(g), prevOf(g.key)[metric.value]) : null);
const liveCount = (key: string) => groupLiveCount(all.value, groupBy.value, key);
const menu = (key: string) => [
  [{ label: "Mettre en pause ce groupe", icon: "i-lucide-pause", disabled: !liveCount(key), onSelect: () => pauseOf(groupBy.value, key) }],
  [1, 2, 3].filter((n) => n < liveCount(key)).map((n) => ({ label: `Plafonner à ${n}`, icon: "i-lucide-gauge", onSelect: () => capOf(groupBy.value, key, n) })),
].filter((g) => g.length);
</script>

<template>
  <ControlCard title="Consommation par groupe" hint="Qui a consommé quoi, jour par jour : un groupe dérive-t-il ?">
    <template v-if="!live" #aside><ControlSeg v-model="metric" :options="metricOptions" aria="Mesure" /></template>
    <ChartStack :cols="cols" :series="series" :fmt="fmt" :label="`${metric === 'cost' ? 'Coût' : 'Quota'} par jour et par groupe`" />
    <ul class="leg" role="list">
      <li v-for="(g, i) in top" :key="g.key">
        <span class="nm"><i :style="{ background: colorOf(groupBy, g.key, i) }" />{{ labelOf(groupBy, g.key) }}</span>
        <b class="num">{{ fmt(val(g)) }}</b>
        <span class="sh num">{{ pct(rate(val(g), total)) }}</span>
        <small v-if="dl(g) !== null" class="num" :data-tone="Math.abs(dl(g)!) < 0.05 ? 'flat' : dl(g)! > 0 ? 'bad' : 'good'">{{ dl(g)! > 0 ? "▲" : "▼" }} {{ signedPct(dl(g)!) }}</small><small v-else />
        <UDropdownMenu v-if="!live && g.key !== OTHERS && g.key !== NO_TASK" :items="menu(g.key)" :content="{ align: 'end' }"><UButton icon="i-lucide-ellipsis" color="neutral" variant="ghost" size="sm" :aria-label="`Agir sur ${labelOf(groupBy, g.key)}`" /></UDropdownMenu><span v-else />
      </li>
    </ul>
    <p v-if="live" class="cn">{{ costNote }}</p>
  </ControlCard>
</template>

<style scoped>
.leg { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--sk-line); }
.leg li { display: grid; grid-template-columns: minmax(100px, 1fr) 80px 48px 76px 32px; align-items: center; gap: 10px; padding: 6px 0; border-bottom: 1px solid var(--sk-line); font-size: 13px; }
.nm { display: flex; align-items: center; gap: 8px; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; } .nm i { flex: none; width: 9px; height: 9px; border-radius: 2px; }
.leg b { text-align: right; } .sh { text-align: right; color: var(--sk-ink3); font-size: 12px; }
small { text-align: right; font-size: 12px; color: var(--sk-ink3); } small[data-tone="bad"] { color: var(--sk-bad); } small[data-tone="good"] { color: var(--sk-ok); }
@media (max-width: 520px) { .leg li { grid-template-columns: minmax(0, 1fr) 64px 64px 32px; } .sh { display: none; } }
.cn { margin: 8px 0 0; font-size: 12.5px; color: var(--sk-ink3); }
</style>
