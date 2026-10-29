<script setup lang="ts">
import { WAIT_THRESHOLDS, type Health, type IncidentGroup } from "~/utils/homeHealth";

// La santé de la boucle d'auto-amélioration : les stats et les incidents du cœur ne couvrent que celle-ci, pas les autres contextes.
// Les seuils d'attente sont les défauts du cœur (le snapshot ne les sert pas) : l'interface le dit.
const props = defineProps<{ health: Health | null; groups: IncidentGroup[] }>();

type Gauge = { key: string; label: string; value: string; target: string; v: number; t: number; over: boolean };
const dayMin = WAIT_THRESHOLDS.dayMs / 60_000, weekMin = WAIT_THRESHOLDS.weekMs / 60_000;
const gauges = computed<Gauge[]>(() => {
  const h = props.health;
  if (!h) return [];
  const out: Gauge[] = [];
  if (h.median) out.push({ key: "median", label: "Médiane de livraison", value: dur(h.median.min), target: `cible ${dur(h.median.targetMin)}`, v: h.median.min, t: h.median.targetMin, over: h.median.over });
  for (const w of h.waits) {
    out.push({ key: `${w.cause}-day`, label: `${w.label}, moyenne par jour`, value: `${dur(w.perDayMin)} par jour`, target: `contre ${dur(dayMin)} par défaut`, v: w.perDayMin, t: dayMin, over: w.overDay });
    out.push({ key: `${w.cause}-week`, label: `${w.label}, moyenne par semaine`, value: `${dur(w.perWeekMin)} par semaine`, target: `contre ${dur(weekMin)} par défaut`, v: w.perWeekMin, t: weekMin, over: w.overWeek });
  }
  return out;
});
const pos = (g: Gauge) => { const max = Math.max(g.v, g.t) * 1.3; return { value: `${((g.v / max) * 100).toFixed(1)}%`, tick: `${((g.t / max) * 100).toFixed(1)}%` }; };
const aria = (g: Gauge) => `${g.label} : ${g.value}, ${g.target}, ${g.over ? "au-dessus" : "dans la limite"}`;
// Ce que les moyennes dérivent : le cumul d'attente du verdict sur la fenêtre.
const verdictWait = computed(() => { const w = props.health?.waits.find((x) => x.cause === "verdict"); return w && props.health ? `${Math.round((w.perDayMin * props.health.windowDays) / 60)} h d'attente de verdict sur ${props.health.windowDays} j` : ""; });
</script>

<template>
  <HomePanel v-if="health || groups.length" id="home-health" :title="`Auto-amélioration · ${health?.windowDays ?? 30} j`">
    <template v-if="health">
      <div v-for="g in gauges" :key="g.key" class="g" :data-over="g.over || undefined">
        <div class="gh">
          <span class="gl">{{ g.label }}</span>
          <span class="gv" :class="{ over: g.over }">{{ g.value }}<span v-if="g.over" class="flag">au-dessus</span><span class="gt"> · {{ g.target }}</span></span>
        </div>
        <div class="bar" role="img" :aria-label="aria(g)"><span class="fill" :style="{ width: pos(g).value }" /><span class="tick" :style="{ left: pos(g).tick }" /></div>
      </div>
      <p v-if="health.counters.length" class="cnt"><span v-for="c in health.counters" :key="c.label"><b>{{ c.n }}</b> {{ c.label }}</span></p>
    </template>

    <template v-if="groups.length">
      <h3 class="sub-h">Incidents</h3>
      <ul class="incs" role="list" aria-label="Incidents par type">
        <li v-for="g in groups" :key="g.type" class="inc">
          <span class="il">{{ g.title }}</span>
          <span class="ic2">
            <template v-if="g.current.n"><b>{{ g.current.n }} en cours</b> <span class="mono">{{ g.current.tasks.join(", ") }}</span></template>
            <span v-if="g.past" class="old">{{ g.current.n ? "+ " : "" }}{{ g.past }} {{ g.past > 1 ? "anciens" : "ancien" }}</span>
          </span>
        </li>
      </ul>
    </template>

    <p class="note-d">
      <template v-if="health">Mesures de l'auto-amélioration seulement : les autres contextes n'y figurent pas et le contexte choisi ne les filtre pas.
        <template v-if="health.waits.length">Attentes : moyennes dérivées{{ verdictWait ? ` de ${verdictWait}` : "" }}, pas des mesures sur 24 h ou 7 j ; seuils par défaut, que le cœur ne communique pas.</template>
      </template>
      <template v-if="groups.length"> Incidents : sans date, comptés sur tout le journal ; « en cours » = la carte vit encore.</template>
    </p>
  </HomePanel>
</template>

<style scoped>
.g { margin-bottom: 11px; }
.gh { display: flex; flex-direction: column; font-size: 12px; margin-bottom: 4px; }
.gl { color: var(--sk-ink2); }
.gv { font-weight: 600; font-size: 13px; color: var(--sk-ink); }
.gv.over { color: var(--sk-warn); }
.gv .gt { font-weight: 400; color: var(--sk-ink2); }
.flag { padding: 0 6px; margin-left: 6px; border: 1px solid currentColor; border-radius: 99px; font: 600 10px/15px var(--sk-font-mono); letter-spacing: .05em; text-transform: uppercase; }
.bar { position: relative; height: 6px; border-radius: 99px; background: var(--sk-sunk); }
.fill { position: absolute; inset: 0 auto 0 0; border-radius: 99px; background: var(--sk-ok); }
.g[data-over] .fill { background: var(--sk-warn); }
.tick { position: absolute; top: -3px; bottom: -3px; width: 2px; margin-left: -1px; background: var(--sk-ink); border-radius: 1px; }
.cnt { display: flex; flex-wrap: wrap; gap: 2px 14px; margin: 14px 0 12px; font-size: 12px; color: var(--sk-ink2); }
.cnt b { font-size: 13px; color: var(--sk-ink); font-weight: 600; }
.sub-h { margin: 14px 0 6px; font: 600 11px/1 var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--sk-ink2); }
.incs { display: flex; flex-direction: column; gap: 6px; margin: 0; padding: 0; list-style: none; }
.inc { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 2px 10px; padding: 7px 10px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-surface); font-size: 12px; }
.il { font-weight: 600; color: var(--sk-ink); }
.ic2 { color: var(--sk-ink); }
.ic2 b { font-weight: 600; }
.ic2 .mono { font-size: 11px; color: var(--sk-ink2); }
.old { margin-left: 6px; color: var(--sk-ink3); }
.note-d { margin: 10px 0 0; font-size: 11px; color: var(--sk-ink3); line-height: 1.4; }
</style>
