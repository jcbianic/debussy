<script setup lang="ts">
import type { Strategy } from "~/utils/vocab";
// Bandeau de pilotage : ce qui tourne, le quota de la fenêtre de 5 h et sa projection, l'interrupteur d'arrêt, et les leviers
// au plus près des chiffres. Les leviers sont les mêmes que dans Réglages (une seule source).
const { gw, all, levers, maxSlots, system, agentsOn, agentsOffSince, setAgents, setMaxRunning, setStrategy, setReserve } = useControl();
const live = computed(() => all.value.filter(isLive).length);
const local = computed(() => slotsUsed(all.value));
const five = computed(() => system.value.quota?.fiveHour);
const proj = computed(() => (five.value ? projectWindow(five.value.percent, five.value.resetsInMin) : null));
const lvl = (p: number) => (p >= 100 ? "bad" : p >= 80 ? "warn" : "ok");

// Les steppers préparent un changement, « Appliquer » le fait : l'aperçu dit ce qu'il va provoquer avant.
const ceiling = ref(levers.value.maxRunning);
const reserve = ref(levers.value.reserve);
watch(() => levers.value.maxRunning, (v) => (ceiling.value = v));
watch(() => levers.value.reserve, (v) => (reserve.value = v));
const preview = computed(() => describeCeiling(ceilingPreview(all.value, levers.value.maxRunning, ceiling.value)));
</script>

<template>
  <section class="pilot" aria-label="Pilotage">
    <div class="kpis">
      <div v-if="gw.has('sessions')" class="k">
        <span class="eb">Sessions en cours</span>
        <b class="big num">{{ live }}</b>
        <small class="num">machine {{ local }} / {{ maxSlots ?? '—' }} · cloud {{ live - local }}</small>
      </div>
      <div v-if="five" class="k">
        <span class="eb">Quota, fenêtre 5 h</span>
        <b class="big num" :data-lvl="lvl(five.percent)">{{ five.percent }} %</b>
        <div class="track" :title="`Projection de fin de fenêtre : ${proj} %`"><span class="fill" :data-lvl="lvl(five.percent)" :style="{ width: Math.min(100, five.percent) + '%' }" /><span v-if="proj !== null && proj > five.percent" class="proj" :data-lvl="lvl(proj)" :style="{ left: Math.min(100, five.percent) + '%', width: Math.max(0, Math.min(100, proj) - five.percent) + '%' }" /></div>
        <small class="num" :data-lvl="lvl(proj ?? 0)">Projection fin de fenêtre {{ proj }} % · réinitialisation dans {{ fmtIn(five.resetsInMin) }}</small>
      </div>
      <div v-if="gw.has('agents-switch')" class="k kill" :data-off="!agentsOn || undefined">
        <span class="eb">Interrupteur d'arrêt</span>
        <b>{{ agentsOn ? "Les agents travaillent" : `Suspendus depuis ${agentsOffSince}` }}</b>
        <UButton :label="agentsOn ? 'Suspendre' : 'Relancer'" :icon="agentsOn ? 'i-lucide-octagon-pause' : 'i-lucide-play'" :color="agentsOn ? 'error' : 'success'" variant="soft" size="sm" class="self-start" @click="setAgents(!agentsOn)" />
      </div>
    </div>

    <div v-if="!gw.live.value" class="levers" role="group" aria-label="Leviers (simulés)">
      <div class="lv">
        <label for="lv-max">Sessions simultanées (machine)</label>
        <div class="row"><UInputNumber id="lv-max" v-model="ceiling" :min="1" :max="12" class="w-28" /><UButton label="Appliquer" size="sm" color="neutral" variant="outline" :disabled="ceiling === levers.maxRunning" @click="setMaxRunning(ceiling)" /></div>
        <small v-if="gw.has('sessions')" class="prev" :data-warn="ceiling < levers.maxRunning || undefined">{{ preview }}</small>
      </div>
      <div class="lv">
        <label for="lv-strat">Stratégie de quota</label>
        <USelect id="lv-strat" :model-value="levers.strategy" :items="STRATEGIES" value-key="value" class="w-full max-w-60" @update:model-value="setStrategy($event as Strategy)" />
        <small>{{ STRATEGIES.find((s) => s.value === levers.strategy)?.description }}</small>
      </div>
      <div class="lv">
        <label for="lv-res">Réserve auto-amélioration</label>
        <div class="row"><UInputNumber id="lv-res" v-model="reserve" :min="0" :max="50" :step="5" class="w-28" /><UButton label="Appliquer" size="sm" color="neutral" variant="outline" :disabled="reserve === levers.reserve" @click="setReserve(reserve)" /></div>
        <small>Part du quota que les autres workflows n'entament pas (en % de la capacité).</small>
      </div>
    </div>
  </section>
</template>

<style scoped>
.pilot { display: flex; flex-direction: column; gap: 14px; padding: 14px 16px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px 24px; }
.k { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
.eb { font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
.big { font: 600 30px/1 var(--sk-font-display); letter-spacing: -.02em; }
.big[data-lvl="warn"], small[data-lvl="warn"] { color: var(--sk-warn); } .big[data-lvl="bad"], small[data-lvl="bad"] { color: var(--sk-bad); }
small { font-size: 12.5px; color: var(--sk-ink3); }
.track { position: relative; height: 8px; border-radius: 99px; background: var(--sk-sunk); overflow: hidden; }
.fill { position: absolute; inset: 0 auto 0 0; background: var(--sk-ok); } .fill[data-lvl="warn"] { background: var(--sk-warn); } .fill[data-lvl="bad"] { background: var(--sk-bad); }
.proj { position: absolute; top: 0; bottom: 0; background: color-mix(in oklab, var(--sk-warn) 35%, transparent); } .proj[data-lvl="bad"] { background: color-mix(in oklab, var(--sk-bad) 35%, transparent); }
.kill b { font-size: 14px; } .kill[data-off] b { color: var(--sk-bad); }
.levers { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 14px 24px; padding-top: 14px; border-top: 1px solid var(--sk-line); }
.lv { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.lv label { font: 600 12.5px var(--sk-font-ui); }
.row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.prev { color: var(--sk-ink2); font-weight: 500; } .prev[data-warn] { color: var(--sk-warn); font-weight: 600; }
</style>
