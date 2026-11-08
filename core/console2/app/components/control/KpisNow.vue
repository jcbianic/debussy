<script setup lang="ts">
// Repères de la page Temps réel (données simulées) : ce qui tourne, ce que ça coûte, ce qui attend, le quota de la fenêtre de 5 h.
const { all, levers, maxSlots, attention, system } = useControl();
const live = computed(() => all.value.filter(isLive));
const queued = computed(() => all.value.filter((s) => s.state === "queued").length);
const spent = computed(() => live.value.reduce((a, s) => a + s.cost, 0));
const five = computed(() => system.value.quota?.fiveHour);
</script>

<template>
  <ul class="kpis" role="list">
    <li><span class="eb">Sessions actives</span><b class="big num">{{ live.length }}<small v-if="queued"> + {{ queued }} en file</small></b><small>plafond de {{ maxSlots ?? '—' }} sur la machine</small></li>
    <li><span class="eb">Coût des sessions actives</span><b class="big num">{{ usd(spent) }}</b><small>cumulé depuis leur démarrage</small></li>
    <li><span class="eb">À traiter</span><b class="big num">{{ attention.length }}</b><small>incidents, attentes, blocages</small></li>
    <li><span class="eb">Quota 5 h</span><b class="big num">{{ five ? `${Math.round(five.percent)} %` : "—" }}</b><small>{{ five ? `se renouvelle ${five.resetAt}` : "non mesuré" }}</small></li>
  </ul>
</template>

<style scoped>
.kpis { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; }
.kpis li { display: flex; flex-direction: column; gap: 4px; padding: 12px 14px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.eb { font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
.big { font: 600 26px/1.1 var(--sk-font-display); letter-spacing: -.02em; } .big small { font-size: 14px; color: var(--sk-ink3); font-weight: 500; }
.kpis small { font-size: 12px; color: var(--sk-ink3); }
</style>
