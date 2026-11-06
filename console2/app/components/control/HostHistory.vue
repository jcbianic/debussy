<script setup lang="ts">
// L'historique de la charge de la machine : trois courbes (CPU par cœur, mémoire disponible, swap) en % de 0 à 100, sur la période choisie. Des props seulement,
// aucun appel au cœur (useHostHistory). Un trou dans les relevés est un trou dans la courbe, jamais un zéro. Son SVG s'adapte à la largeur (téléphone compris).
import type { HostHistoryPeriod, HostHistoryView } from "../../../contract-guildery/host-history";
import { segments, type HostMetric } from "../../utils/hostHistory";

const props = defineProps<{ view: HostHistoryView | null; error: string; missing: boolean; served: boolean }>();
const period = defineModel<HostHistoryPeriod>({ required: true });

const PERIODS = [{ value: "24h", label: "24 h" }, { value: "7d", label: "7 j" }, { value: "30d", label: "30 j" }];
const WINDOW_MS: Record<HostHistoryPeriod, number> = { "24h": 864e5, "7d": 7 * 864e5, "30d": 30 * 864e5 };
const CURVES: { key: HostMetric; name: string; color: string }[] = [
  { key: "cpu", name: "CPU (charge par cœur)", color: "var(--sk-accent)" },
  { key: "mem", name: "Mémoire disponible", color: "var(--sk-ok)" },
  { key: "swap", name: "Swap utilisé", color: "var(--sk-warn)" },
];

const W = 600, H = 160, L = 6, R = 6, T = 6, B = 6;
const win = computed(() => { const end = props.view?.points.at(-1) ? Math.max(Date.now(), Date.parse(props.view.points.at(-1)!.at)) : Date.now(); return { from: end - WINDOW_MS[period.value], end }; });
const x = (t: number) => L + ((t - win.value.from) / (win.value.end - win.value.from)) * (W - L - R);
const y = (v: number) => T + (H - T - B) * (1 - Math.min(100, Math.max(0, v)) / 100);
const lines = computed(() => CURVES.map((c) => ({ ...c, segs: props.view ? segments(props.view, c.key).map((s) => s.map((p) => ({ x: x(p.t), y: y(p.v) }))) : [] })));
const sinceText = computed(() => (props.view?.since ? new Date(props.view.since).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : ""));
const status = computed(() => {
  if (!props.served) return "Pas d'historique en démonstration : il vient des relevés du cœur, rien n'est simulé.";
  if (props.missing) return "Ce cœur ne sert pas encore l'historique de la machine.";
  if (props.error) return "";
  if (!props.view) return "Lecture de l'historique…";
  if (!props.view.points.length) return "Pas encore de relevé.";
  return `Relevés ${props.view.source === "fine" ? "toutes les 5 min" : "horaires"} depuis ${sinceText.value}.`;
});
const shown = computed(() => props.served && !props.missing && !props.error && !!props.view?.points.length);
</script>

<template>
  <div class="hh">
    <ControlSeg v-if="served && !missing" v-model="period" :options="PERIODS" aria="Période de l'historique" label="Période" />
    <p v-if="error" class="m err" role="alert">L'historique n'est pas lisible : {{ error }}</p>
    <p v-else class="m" role="status">{{ status }}</p>
    <template v-if="shown">
      <svg :viewBox="`0 0 ${W} ${H}`" preserveAspectRatio="none" role="img" aria-label="Historique de la charge de la machine : CPU, mémoire disponible et swap, en pourcentage">
        <g v-for="g in [0, 25, 50, 75, 100]" :key="g"><line :x1="L" :x2="W - R" :y1="y(g)" :y2="y(g)" class="grid" /></g>
        <template v-for="l in lines" :key="l.key">
          <template v-for="(s, i) in l.segs" :key="i">
            <polyline v-if="s.length > 1" :points="s.map((p) => `${p.x},${p.y}`).join(' ')" fill="none" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke" :style="{ stroke: l.color }" />
            <line v-else :x1="s[0]!.x" :x2="s[0]!.x + 0.01" :y1="s[0]!.y" :y2="s[0]!.y" stroke-width="4" stroke-linecap="round" vector-effect="non-scaling-stroke" :style="{ stroke: l.color }" />
          </template>
        </template>
      </svg>
      <ul class="lg"><li v-for="c in CURVES" :key="c.key"><i :style="{ background: c.color }" />{{ c.name }}</li><li>échelle de 0 à 100 %</li></ul>
    </template>
  </div>
</template>

<style scoped>
.hh { display: flex; flex-direction: column; gap: 10px; align-items: flex-start; min-width: 0; }
.m { margin: 0; font-size: 12.5px; color: var(--sk-ink3); } .err { color: var(--sk-bad); }
svg { width: 100%; height: 160px; display: block; padding: 4px 0; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.grid { stroke: var(--sk-line); stroke-width: 1; vector-effect: non-scaling-stroke; }
.lg { display: flex; flex-wrap: wrap; gap: 6px 16px; margin: 0; padding: 0; list-style: none; font-size: 12.5px; color: var(--sk-ink2); }
.lg li { display: inline-flex; align-items: center; gap: 6px; } .lg i { width: 14px; height: 3px; border-radius: 2px; }
</style>
