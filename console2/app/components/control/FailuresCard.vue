<script setup lang="ts">
// Échecs : le taux par jour et par lieu (un pic cloud est-il en cours ?), le taux par activité et lieu, les causes avec le coût
// gaspillé, les échecs récents. Levier : tours max par activité, dans la ligne.
// `live` : la période et le jour d'aujourd'hui tirés de la consommation réelle du cœur ; sans lui, l'historique simulé. En réel, le lieu et
// l'activité sont souvent inconnus : le taux par lieu et le tableau par activité (et le levier de tours max) ne sont pas montrés, le taux
// est global, et le coût n'est celui que des sessions dont il est connu.
import type { Activity, HistRow } from "~/data/types";
import type { Period } from "~/utils/consumption";
const props = defineProps<{ live?: { p: Period<HistRow>; today: number } }>();
const { p: simP, levers, setLever, HIST_TODAY } = useControl();
const p = computed<Period<HistRow>>(() => props.live?.p ?? simP.value);
const today = computed(() => props.live?.today ?? HIST_TODAY);
const live = computed(() => !!props.live);
const dailyAll = computed(() => failureDailyTotal(p.value.cur, Math.min(p.value.span, 30)).map((c) => ({ label: dayLabel(c.day, today.value), title: `${dayLabel(c.day, today.value)} (3 j glissants)`, vals: { all: c.all } })));
const costed = computed(() => aggregate(p.value.cur.filter((s) => !s.ok && !s.stopped)));
const place = (w: HistRow["where"]) => (w === "cloud" ? "cloud" : w === "local" ? "machine" : "lieu inconnu");
const actLabel = (a: HistRow["activity"]) => ACTIVITY_LABEL[a as Activity] ?? a;
const daily = computed(() => failureDaily(p.value.cur, Math.min(p.value.span, 30)).map((c) => ({ label: dayLabel(c.day, today.value), title: `${dayLabel(c.day, today.value)} (3 j glissants)`, vals: { local: c.local, cloud: c.cloud } })));
const rows = computed(() => failureByActivity(p.value.cur));
const causes = computed(() => failureCauses(p.value.cur));
const recent = computed(() => recentFailures(p.value.cur, 8));
const wasted = computed(() => causes.value.reduce((a, c) => a + c.cost, 0));
const maxN = computed(() => Math.max(1, ...causes.value.map((c) => c.n)));
const turns = reactive<Record<string, number>>({ ...levers.value.maxTurns });
watch(() => levers.value.maxTurns, (v) => Object.assign(turns, v), { deep: true });
const when = (s: { day: number; arrivalMin: number }) => `${dayLabel(s.day, today.value)} ${hhmm(s.arrivalMin)}`;
</script>

<template>
  <ControlCard title="Échecs" hint="Où ça échoue, pourquoi, ce que ça coûte, et jusqu'où laisser tourner une session.">
    <template v-if="live">
      <p class="leg"><span>Taux d'échec par jour, tous lieux confondus, lissé sur 3 jours ; les sessions arrêtées ne comptent pas</span></p>
      <ChartLine :cols="dailyAll" :series="[{ key: 'all', name: 'Taux d\'échec', color: 'var(--sk-bad)' }]" :fmt="(n) => pct(n)" label="Taux d'échec par jour" />
      <p class="leg"><span>Le lieu et l'activité de la plupart des sessions ne sont pas encore journalisés : le taux par lieu et par activité arrive avec les nouvelles sessions.</span></p>
    </template>
    <template v-else>
    <p class="leg"><span><i style="background: var(--loc-local)" />Machine</span><span><i style="background: var(--loc-cloud)" />Cloud</span><span>Taux d'échec par jour, lissé sur 3 jours</span></p>
    <ChartLine :cols="daily" :series="[{ key: 'local', name: 'Machine', color: 'var(--loc-local)' }, { key: 'cloud', name: 'Cloud', color: 'var(--loc-cloud)' }]" :fmt="(n) => pct(n)" label="Taux d'échec par jour, machine et cloud" />

    <div v-if="!live" class="tbl" role="table" aria-label="Taux d'échec par activité et tours max">
      <div class="hd" role="row"><span role="columnheader">Activité</span><span role="columnheader">Échecs machine</span><span role="columnheader">Échecs cloud</span><span role="columnheader">Tours max</span></div>
      <div v-for="r in rows" :key="r.activity" class="tr" role="row">
        <span role="cell"><b>{{ ACTIVITY_LABEL[r.activity] }}</b></span>
        <span role="cell" class="rt"><span class="mini"><i :style="{ width: Math.min(100, r.localRate * 300) + '%', background: 'var(--loc-local)' }" /></span><b class="num">{{ pct(r.localRate, 1) }}</b></span>
        <span role="cell" class="rt"><span class="mini"><i :style="{ width: Math.min(100, r.cloudRate * 300) + '%', background: 'var(--loc-cloud)' }" /></span><b class="num">{{ pct(r.cloudRate, 1) }}</b></span>
        <span role="cell" class="tn"><UInputNumber v-model="turns[r.activity]" :min="5" :max="300" :step="5" size="sm" class="w-28" :aria-label="`Tours max : ${ACTIVITY_LABEL[r.activity]}`" /><UButton v-if="turns[r.activity] !== levers.maxTurns[r.activity]" label="Appliquer" size="xs" color="neutral" variant="outline" @click="setLever({ lever: 'maxTurns', activity: r.activity, value: turns[r.activity]! })" /></span>
      </div>
    </div>

    </template>

    <div class="two">
      <div>
        <h3>Causes <small class="num">{{ usd(wasted, 0) }} gaspillés<template v-if="live"> · coût connu pour {{ costed.costed }} échec{{ costed.costed > 1 ? "s" : "" }} sur {{ costed.fail }}</template></small></h3>
        <ul class="cs" role="list"><li v-for="c in causes" :key="c.cause"><span>{{ causeText(c.cause) }}</span><span class="mini"><i :style="{ width: (c.n / maxN) * 100 + '%', background: 'var(--sk-bad)' }" /></span><b class="num">{{ c.n }}</b><small class="num">{{ usd(c.cost, 0) }}</small></li></ul>
      </div>
      <div>
        <h3>Échecs récents</h3>
        <ul class="rc" role="list"><li v-for="(s, i) in recent" :key="i"><span class="num">{{ when(s) }}</span><span><b>{{ actLabel(s.activity) }}</b> · {{ place(s.where) }}<small>{{ s.task ?? "hors tâche" }} · {{ s.cause ? causeText(s.cause) : "" }}</small></span><small class="num">{{ s.cost === undefined ? "" : usd(s.cost) }}</small></li></ul>
      </div>
    </div>
  </ControlCard>
</template>

<style scoped>
.leg { display: flex; flex-wrap: wrap; gap: 4px 16px; margin: 0; font-size: 12px; color: var(--sk-ink3); } .leg span { display: inline-flex; align-items: center; gap: 6px; } .leg i { width: 10px; height: 10px; border-radius: 2px; }
.tbl { display: flex; flex-direction: column; }
.hd, .tr { display: grid; grid-template-columns: minmax(110px, 1fr) minmax(110px, 1fr) minmax(110px, 1fr) 190px; align-items: center; gap: 12px; padding: 8px 0; border-bottom: 1px solid var(--sk-line); font-size: 13px; }
.hd { padding-top: 0; font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
.rt { display: grid; grid-template-columns: minmax(40px, 1fr) 50px; align-items: center; gap: 8px; } .rt b { text-align: right; }
.mini { height: 8px; border-radius: 99px; background: var(--sk-sunk); overflow: hidden; } .mini i { display: block; height: 100%; }
.tn { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.two { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr)); gap: 20px 32px; }
h3 { display: flex; gap: 10px; margin: 0 0 6px; font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); } h3 small { margin-left: auto; text-transform: none; letter-spacing: 0; font-weight: 500; }
.cs, .rc { list-style: none; margin: 0; padding: 0; } small { color: var(--sk-ink3); font-size: 12px; }
.cs li { display: grid; grid-template-columns: minmax(110px, 1.2fr) minmax(40px, 1fr) 28px 52px; align-items: center; gap: 8px; padding: 5px 0; border-top: 1px solid var(--sk-line); font-size: 13px; } .cs li b, .cs li small { text-align: right; }
.rc li { display: grid; grid-template-columns: 92px minmax(0, 1fr) auto; gap: 10px; padding: 6px 0; border-top: 1px solid var(--sk-line); font-size: 13px; } .rc li > span:nth-child(2) { display: flex; flex-direction: column; } .rc li > .num:first-child { color: var(--sk-ink3); font-size: 12px; }
@media (max-width: 760px) { .hd { display: none; } .tr { grid-template-columns: 1fr 1fr; } .tr > :first-child, .tr > :last-child { grid-column: 1 / -1; } }
</style>
