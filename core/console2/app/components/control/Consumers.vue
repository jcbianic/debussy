<script setup lang="ts">
// Qui consomme : la fenêtre de 5 h répartie par groupe. Répond à « qu'est-ce qui me coûte du quota là, maintenant ? »
// et donne le geste tout de suite : mettre en pause le groupe ou le plafonner.
const { gw, all, groupBy, system, labelOf, colorOf, pauseOf, capOf } = useControl();
const { show, hide } = useChartTip();
const five = computed(() => system.value.quota?.fiveHour);
const rows = computed(() => (five.value ? quotaShare(all.value, groupBy.value, five.value.percent) : []));
const menu = (r: { key: string; live: number }) => [
  [{ label: "Mettre en pause ce groupe", icon: "i-lucide-pause", disabled: !r.live, onSelect: () => pauseOf(groupBy.value, r.key) }],
  [1, 2, 3].filter((n) => n < r.live).map((n) => ({ label: `Plafonner à ${n}`, icon: "i-lucide-gauge", onSelect: () => capOf(groupBy.value, r.key, n) })),
].filter((g) => g.length);
</script>

<template>
  <ControlCard title="Qui consomme" hint="Part de la fenêtre de 5 h, nombre de sessions, coût. Pour décider qui freiner.">
    <p v-if="!gw.has('sessions')" class="empty">La répartition par groupe arrive avec le cœur : il ne liste pas encore les sessions.</p>
    <p v-else-if="!five" class="empty">Le cœur ne mesure pas encore le quota de ce compte.</p>
    <ul v-else class="rows" role="list">
      <li v-for="(r, i) in rows" :key="r.key" class="r">
        <span class="nm"><i :style="{ background: colorOf(groupBy, r.key, i) }" />{{ labelOf(groupBy, r.key) }}</span>
        <div class="track" @pointermove="show($event, { title: labelOf(groupBy, r.key), rows: [{ label: 'Part de la fenêtre 5 h', value: nf(r.percent, 1) + ' %' }, { label: 'Sessions', value: `${r.sessions} (${r.live} actives)` }, { label: 'Coût', value: usd(r.cost) }] })" @pointerleave="hide"><span :style="{ width: r.percent + '%', background: colorOf(groupBy, r.key, i) }" /></div>
        <span class="v num"><b>{{ nf(r.percent) }} %</b></span>
        <span class="n num">{{ r.sessions }} session{{ r.sessions > 1 ? "s" : "" }} · {{ usd(r.cost) }}</span>
        <UDropdownMenu v-if="!gw.live.value" :items="menu(r)" :content="{ align: 'end' }"><UButton icon="i-lucide-ellipsis" color="neutral" variant="ghost" size="sm" :aria-label="`Agir sur ${labelOf(groupBy, r.key)}`" :disabled="!r.live" /></UDropdownMenu>
      </li>
      <li class="foot"><span>Total de la fenêtre</span><b class="num">{{ five.percent }} %</b></li>
    </ul>
  </ControlCard>
</template>

<style scoped>
.empty { margin: 0; color: var(--sk-ink3); font-size: 13.5px; }
.rows { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.r { display: grid; grid-template-columns: minmax(96px, 150px) minmax(60px, 1fr) 46px minmax(0, auto) 32px; align-items: center; gap: 10px; font-size: 13.5px; }
.nm { display: flex; align-items: center; gap: 8px; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; } .nm i { flex: none; width: 9px; height: 9px; border-radius: 2px; }
.track { height: 10px; border-radius: 99px; background: var(--sk-sunk); overflow: hidden; } .track span { display: block; height: 100%; border-radius: inherit; min-width: 2px; }
.v { text-align: right; } .n { color: var(--sk-ink3); font-size: 12.5px; text-align: right; white-space: nowrap; }
.foot { display: flex; justify-content: space-between; padding-top: 8px; border-top: 1px solid var(--sk-line); font-size: 12.5px; color: var(--sk-ink3); } .foot b { color: var(--sk-ink); }
@media (max-width: 640px) { .r { grid-template-columns: minmax(0, 1fr) 46px 32px; } .track { grid-column: 1 / -1; grid-row: 2; } .n { grid-column: 1 / 3; grid-row: 3; text-align: left; } .r > :last-child { grid-column: 3; grid-row: 1; } .nm { grid-column: 1; } .v { grid-column: 2; grid-row: 1; } }
</style>
