<script setup lang="ts">
import type { Place } from "~/utils/vocab";
// Machine contre cloud : la part des sessions et du coût, et l'attente en file subie par activité. Décision : relever le plafond
// ou déplacer l'activité vers le cloud. Le levier « placement par défaut » est dans la ligne de chaque activité.
const { gw, p, levers, maxSlots, setLever } = useControl();
const { show, hide } = useChartTip();
const rows = computed(() => placementByActivity(p.value.cur));
const prevTotals = computed(() => placementTotals(p.value.prev));
const totals = computed(() => placementTotals(p.value.cur));
const q = computed(() => simulateQueue(p.value.cur, levers.value.maxRunning));
const maxWait = computed(() => Math.max(1, ...rows.value.map((r) => r.meanWait)));
const split = (label: string, cloud: number, prev: number | null) => ({ label, cloud, prev });
const bars = computed(() => [split("Sessions", totals.value.cloudSessions, p.value.hasPrev ? prevTotals.value.cloudSessions : null), split("Coût", totals.value.cloudCost, p.value.hasPrev ? prevTotals.value.cloudCost : null)]);
</script>

<template>
  <ControlCard title="Machine et cloud" hint="Où tourne le travail, et qui attend la machine : relever le plafond ou déplacer vers le cloud ?">
    <div class="splits">
      <div v-for="b in bars" :key="b.label" class="sp">
        <span class="lb">{{ b.label }}</span>
        <div class="two" @pointermove="show($event, { title: b.label, rows: [{ color: 'var(--loc-local)', label: 'Machine', value: pct(1 - b.cloud) }, { color: 'var(--loc-cloud)', label: 'Cloud', value: pct(b.cloud) }] })" @pointerleave="hide"><i :style="{ width: (1 - b.cloud) * 100 + '%', background: 'var(--loc-local)' }" /><i :style="{ width: b.cloud * 100 + '%', background: 'var(--loc-cloud)' }" /></div>
        <span class="v num"><b>{{ pct(b.cloud) }}</b> cloud<small v-if="b.prev !== null"> ({{ b.cloud >= b.prev ? "+" : "−" }}{{ nf(Math.abs(b.cloud - b.prev) * 100, 1) }} pt)</small></span>
      </div>
      <p class="leg"><span><i style="background: var(--loc-local)" />Machine</span><span><i style="background: var(--loc-cloud)" />Cloud</span></p>
    </div>
    <p class="wait num">Attente subie sur la machine : <b>{{ dur(q.waitTotal) }}</b> cumulées, {{ q.waited }} sessions ont attendu {{ dur(q.meanWait) }} en moyenne (plafond actuel : {{ maxSlots ?? '—' }}).</p>
    <div class="tbl" role="table" aria-label="Placement et attente par activité">
      <div class="hd" role="row"><span role="columnheader">Activité</span><span role="columnheader">Part cloud</span><span role="columnheader">Attente moyenne (machine)</span><span role="columnheader">Placement par défaut</span></div>
      <div v-for="r in rows" :key="r.activity" class="tr" role="row">
        <span role="cell" class="act"><b>{{ ACTIVITY_LABEL[r.activity] }}</b><small class="num">{{ r.n }} sessions</small></span>
        <span role="cell" class="cs"><span class="mini"><i :style="{ width: r.cloudShare * 100 + '%', background: 'var(--loc-cloud)' }" /></span><b class="num">{{ pct(r.cloudShare) }}</b></span>
        <span role="cell" class="wt"><span class="mini"><i :style="{ width: (r.meanWait / maxWait) * 100 + '%', background: 'var(--sk-warn)' }" /></span><b class="num">{{ r.waitedShare ? dur(r.meanWait) : "aucune" }}</b><small v-if="r.waitedShare" class="num">{{ pct(r.waitedShare) }} ont attendu</small></span>
        <span v-if="!gw.live.value" role="cell"><USelect :model-value="levers.placement[r.activity]" :items="PLACES" value-key="value" size="sm" class="w-28" :aria-label="`Placement par défaut : ${ACTIVITY_LABEL[r.activity]}`" @update:model-value="setLever({ lever: 'placement', activity: r.activity, value: $event as Place })" /></span>
      </div>
    </div>
  </ControlCard>
</template>

<style scoped>
.splits { display: flex; flex-direction: column; gap: 8px; }
.sp { display: grid; grid-template-columns: 70px minmax(80px, 1fr) minmax(110px, auto); align-items: center; gap: 10px; font-size: 13px; } .lb { color: var(--sk-ink2); }
.two { display: flex; height: 12px; border-radius: 99px; overflow: hidden; background: var(--sk-sunk); } .two i { display: block; height: 100%; }
.v small { color: var(--sk-ink3); }
.leg { display: flex; gap: 16px; margin: 0; font-size: 12px; color: var(--sk-ink3); } .leg span { display: inline-flex; align-items: center; gap: 6px; } .leg i { width: 10px; height: 10px; border-radius: 2px; }
.wait { margin: 0; padding: 9px 12px; border-radius: var(--sk-radius); background: var(--sk-sunk); font-size: 13px; color: var(--sk-ink2); } .wait b { color: var(--sk-ink); }
.tbl { display: flex; flex-direction: column; }
.hd, .tr { display: grid; grid-template-columns: minmax(110px, 1fr) minmax(120px, 1fr) minmax(170px, 1.3fr) 124px; align-items: center; gap: 12px; padding: 8px 0; border-bottom: 1px solid var(--sk-line); font-size: 13px; }
.hd { font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); padding-top: 0; }
.act { display: flex; flex-direction: column; } small { color: var(--sk-ink3); font-size: 12px; }
.cs, .wt { display: grid; grid-template-columns: minmax(40px, 1fr) auto; align-items: center; gap: 4px 8px; } .wt small { grid-column: 1 / -1; }
.mini { height: 8px; border-radius: 99px; background: var(--sk-sunk); overflow: hidden; } .mini i { display: block; height: 100%; }
@media (max-width: 760px) { .hd { display: none; } .tr { grid-template-columns: 1fr 1fr; } .act { grid-column: 1 / -1; flex-direction: row; gap: 8px; align-items: baseline; } }
</style>
