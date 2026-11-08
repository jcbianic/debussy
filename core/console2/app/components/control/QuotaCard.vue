<script setup lang="ts">
import type { Strategy } from "~/utils/vocab";
// Quota : la consommation par jour contre la capacité, et surtout la part non utilisée (l'abonnement ne se reporte pas : ce
// qu'on ne dépense pas est perdu). La réserve d'auto-amélioration est tracée. Leviers : stratégie et réserve.
const { gw, p, levers, system, HIST_TODAY, setStrategy, setReserve } = useControl();
const days = computed(() => quotaDaily(p.value.cur, p.value.span));
const full = computed(() => days.value.filter((d) => !d.partial));
const unused = computed(() => full.value.reduce((a, d) => a + d.unused, 0) / (Math.max(1, full.value.length) * 100));
const limitDays = computed(() => full.value.filter((d) => d.over > 0 || d.used >= 99.5).length);
const cols = computed(() => days.value.map((d) => ({ label: dayLabel(d.day, HIST_TODAY), title: d.partial ? `${dayLabel(d.day, HIST_TODAY)} (en cours)` : dayLabel(d.day, HIST_TODAY), vals: { used: d.used, unused: d.unused } })));
// La fenêtre de 7 j en cours couvre les jours 0 à N ; les fenêtres closes commencent au jour suivant.
const firstEnded = computed(() => Math.floor((10080 - (system.value.quota?.sevenDay?.resetsInMin ?? 4350)) / 1440) + 1);
const windows = computed(() => quotaWindows(p.value.cur, firstEnded.value, 4).filter((w) => w.toDay < p.value.span));
const wLabel = (w: { fromDay: number; toDay: number }) => `${dayLabel(w.toDay, HIST_TODAY)} – ${dayLabel(w.fromDay, HIST_TODAY)}`;
const reserve = ref(levers.value.reserve);
watch(() => levers.value.reserve, (v) => (reserve.value = v));
</script>

<template>
  <ControlCard title="Quota" hint="Combien du quota je laisse perdre ? Capacité du jour = 1/7 de la fenêtre de 7 jours.">
    <div class="sum">
      <span><b class="num" :data-tone="unused > 0.3 ? 'warn' : 'ok'">{{ pct(unused) }}</b> de la capacité non utilisée, perdue</span>
      <span><b class="num">{{ limitDays }}</b> jour{{ limitDays > 1 ? "s" : "" }} à la limite</span>
    </div>
    <p class="leg"><span><i style="background: var(--ch-1)" />Utilisé</span><span><i class="hatch" />Non utilisé</span><span><i class="dash" />Réserve auto-amélioration ({{ levers.reserve }} %)</span></p>
    <ChartStack :cols="cols" :series="[{ key: 'used', name: 'Utilisé', color: 'var(--ch-1)' }, { key: 'unused', name: 'Non utilisé', color: 'var(--sk-line2)', hatch: true }]" :fmt="(n) => nf(n) + ' %'" :y-max="100" :lines="[{ value: 100 - levers.reserve, label: 'au-dessus : réserve' }]" label="Quota consommé par jour, en pourcentage de la capacité" />
    <div v-if="windows.length" class="win">
      <h3>Fenêtres de 7 jours terminées</h3>
      <div v-for="w in windows" :key="w.fromDay" class="w"><span class="num">{{ wLabel(w) }}</span><div class="tr"><i :style="{ width: (100 - w.unusedPct * 100) + '%' }" /></div><b class="num" :data-tone="w.unusedPct > 0.3 ? 'warn' : 'ok'">{{ pct(w.unusedPct) }} perdus</b></div>
    </div>
    <div v-if="!gw.live.value" class="lev">
      <div class="lv"><label for="q-strat">Stratégie de quota</label><USelect id="q-strat" :model-value="levers.strategy" :items="STRATEGIES" value-key="value" class="w-56" @update:model-value="setStrategy($event as Strategy)" /></div>
      <div class="lv"><label for="q-res">Réserve auto-amélioration</label><div class="row"><UInputNumber id="q-res" v-model="reserve" :min="0" :max="50" :step="5" class="w-28" /><UButton label="Appliquer" size="sm" color="neutral" variant="outline" :disabled="reserve === levers.reserve" @click="setReserve(reserve)" /></div></div>
      <p class="hint">« Consommer tôt » dépense dès que du travail attend : moins de quota perdu, plus de risque d'attendre la réinitialisation.</p>
    </div>
  </ControlCard>
</template>

<style scoped>
.sum { display: flex; flex-wrap: wrap; gap: 6px 24px; font-size: 13.5px; color: var(--sk-ink2); } .sum b { font: 600 22px var(--sk-font-display); color: var(--sk-ink); margin-right: 2px; } .sum b[data-tone="warn"] { color: var(--sk-warn); }
.leg { display: flex; flex-wrap: wrap; gap: 4px 16px; margin: 0; font-size: 12px; color: var(--sk-ink3); } .leg span { display: inline-flex; align-items: center; gap: 6px; } .leg i { width: 10px; height: 10px; border-radius: 2px; }
.hatch { background: repeating-linear-gradient(45deg, var(--sk-sunk) 0 2px, var(--sk-line2) 2px 3px); } .dash { height: 0 !important; width: 16px !important; border-top: 2px dashed var(--sk-ink2); border-radius: 0 !important; }
.win { display: flex; flex-direction: column; gap: 6px; } h3 { margin: 0 0 2px; font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
.w { display: grid; grid-template-columns: 130px minmax(60px, 1fr) 96px; align-items: center; gap: 10px; font-size: 12.5px; color: var(--sk-ink2); }
.tr { height: 8px; border-radius: 99px; background: repeating-linear-gradient(45deg, var(--sk-sunk) 0 3px, var(--sk-line) 3px 4px); overflow: hidden; } .tr i { display: block; height: 100%; background: var(--ch-1); }
.w b { text-align: right; color: var(--sk-ink); } .w b[data-tone="warn"] { color: var(--sk-warn); }
.lev { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 12px 24px; padding-top: 12px; border-top: 1px solid var(--sk-line); }
.lv { display: flex; flex-direction: column; gap: 6px; } .lv label { font: 600 12.5px var(--sk-font-ui); } .row { display: flex; align-items: center; gap: 8px; }
.hint { margin: 0; flex: 1 1 240px; font-size: 12.5px; color: var(--sk-ink3); }
@media (max-width: 520px) { .w { grid-template-columns: 1fr 96px; } .w .tr { grid-column: 1 / -1; grid-row: 2; } }
</style>
