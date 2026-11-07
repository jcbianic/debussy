<script setup lang="ts">
// Pages « Coûts & modèles » (costs) et « Échecs » (failures) : recommandations calculées, quelques repères, puis une carte par question.
// Chaque carte a son levier à côté des chiffres. La période (7, 30 ou 90 j) se choisit dans l'en-tête du panneau.
defineProps<{ part: "costs" | "failures" }>();
const { period, p, levers } = useControl();
const cur = computed(() => aggregate(p.value.cur)), prev = computed(() => aggregate(p.value.prev));
const days = computed(() => quotaDaily(p.value.cur, p.value.span).filter((d) => !d.partial));
const quotaAvg = computed(() => days.value.reduce((a, d) => a + d.used, 0) / Math.max(1, days.value.length));
const prevQuotaAvg = computed(() => { const d = quotaDaily(p.value.prev, p.value.span * 2).filter((x) => x.day >= p.value.span); return d.reduce((a, x) => a + x.used, 0) / Math.max(1, d.length); });
// Un repère : valeur, variation contre la période précédente, et si monter est une bonne nouvelle ou non.
const ok = (a: ReturnType<typeof aggregate>) => rate(a.ok, a.n), cps = (a: ReturnType<typeof aggregate>) => rate(a.cost, a.ok);
type Kpi = { label: string; value: string; d: number | null; upIsBad: boolean; note?: string };
const kpis = computed<Kpi[]>(() => [
  { label: "Coût", value: usd(cur.value.cost, 0), d: delta(cur.value.cost, prev.value.cost), upIsBad: true },
  { label: "Coût par session réussie", value: usd(cps(cur.value)), d: delta(cps(cur.value), cps(prev.value)), upIsBad: true },
  { label: "Taux de réussite", value: pct(ok(cur.value), 1), d: delta(ok(cur.value), ok(prev.value)), upIsBad: false },
  { label: "Quota utilisé par jour", value: pct(quotaAvg.value / 100), d: delta(quotaAvg.value, prevQuotaAvg.value), upIsBad: false },
]);
// Repères de la page Échecs : le taux, le nombre, le coût gaspillé, et la cause la plus fréquente.
const failKpis = computed<Kpi[]>(() => {
  const fails = p.value.cur.filter((s) => !s.ok), counts = new Map<string, number>();
  for (const s of fails) if (s.cause) counts.set(s.cause, (counts.get(s.cause) ?? 0) + 1);
  const top = [...counts].sort((a, b) => b[1] - a[1])[0];
  const fr = (a: ReturnType<typeof aggregate>) => rate(a.fail, a.n);
  return [
    { label: "Taux d'échec", value: pct(fr(cur.value), 1), d: delta(fr(cur.value), fr(prev.value)), upIsBad: true },
    { label: "Sessions échouées", value: `${nf(cur.value.fail)} sur ${nf(cur.value.n)}`, d: delta(cur.value.fail, prev.value.fail), upIsBad: true },
    { label: "Coût des échecs", value: usd(cur.value.failCost, 0), d: delta(cur.value.failCost, prev.value.failCost), upIsBad: true, note: `${pct(rate(cur.value.failCost, cur.value.cost), 1)} du coût total` },
    { label: "Cause n° 1", value: top ? causeText(top[0]) : "—", d: null, upIsBad: true, note: top ? `${pct(top[1] / Math.max(1, fails.length))} des échecs` : undefined },
  ];
});
const recs = computed(() => recommend(p.value.cur, levers.value));
</script>

<template>
  <div class="hist">
    <div class="top">
      <p class="note num">{{ p.span < period ? `Historique disponible : ${p.span} jours. ` : "" }}{{ cur.n }} sessions sur {{ p.span }} jours{{ p.hasPrev ? ", comparées aux " + p.span + " jours précédents" : ", pas de période précédente complète à comparer" }}.</p>
    </div>

    <ControlRecos v-if="part === 'costs'" :recs="recs" />

    <ul class="kpis" role="list">
      <li v-for="k in part === 'costs' ? kpis : failKpis" :key="k.label"><span class="eb">{{ k.label }}</span><b class="big num">{{ k.value }}</b>
        <small v-if="k.d !== null" class="num" :data-tone="Math.abs(k.d) < 0.005 ? 'flat' : (k.d > 0) === k.upIsBad ? 'bad' : 'good'">{{ k.d > 0 ? "▲" : k.d < 0 ? "▼" : "=" }} {{ signedPct(k.d) }} vs période précédente<template v-if="k.note"> · {{ k.note }}</template></small>
        <small v-else>{{ k.note ?? "pas de comparaison" }}</small></li>
    </ul>

    <template v-if="part === 'costs'">
      <ControlQuotaCard />
      <ControlTimeCard />
      <ControlPlacementCard />
      <ControlModelsCard />
    </template>
    <ControlFailuresCard v-else />
  </div>
</template>

<style scoped>
.hist { display: flex; flex-direction: column; gap: 16px; }
.top { display: flex; align-items: center; flex-wrap: wrap; gap: 10px 16px; } .note { margin: 0; font-size: 12.5px; color: var(--sk-ink3); }
.kpis { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; }
.kpis li { display: flex; flex-direction: column; gap: 4px; padding: 12px 14px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.eb { font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
.big { font: 600 26px/1.1 var(--sk-font-display); letter-spacing: -.02em; }
small { font-size: 12px; color: var(--sk-ink3); } small[data-tone="bad"] { color: var(--sk-bad); } small[data-tone="good"] { color: var(--sk-ok); }
</style>
