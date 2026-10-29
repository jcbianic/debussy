<script setup lang="ts">
// Les sessions du contexte, regroupées selon « Regrouper par », avec sous-totaux. Chaque ligne s'ouvre en page de session ;
// les gestes (pause, arrêt, déplacement machine ↔ cloud) sont dans le menu de la ligne.
const { gw, vSessions: sessions, groupBy, contextInfo, labelOf, colorOf, pause, resume, stop, runOnCloud, repatriate } = useControl();
const { contexts } = useConsole();

const groups = computed(() => {
  const by = groupBy.value, map = new Map<string, typeof sessions.value>();
  for (const s of sessions.value) (map.get(liveKey(s, by)) ?? map.set(liveKey(s, by), []).get(liveKey(s, by))!).push(s);
  const order = by === "activity" ? ACTIVITIES as string[] : by === "context" ? contexts.value.map((c) => c.id) : [];
  return [...map].map(([key, list]) => ({ key, list: list.sort((a, b) => a.startedMin - b.startedMin), n: list.filter(isLive).length, cost: list.reduce((a, s) => a + s.cost, 0) }))
    .sort((a, b) => (order.length ? order.indexOf(a.key) - order.indexOf(b.key) : a.key.localeCompare(b.key)));
});
const items = (s: (typeof sessions.value)[number]) => [
  [
    s.state === "paused" ? { label: "Reprendre", icon: "i-lucide-play", onSelect: () => resume(s.id) } : { label: "Mettre en pause", icon: "i-lucide-pause", disabled: !isLive(s), onSelect: () => pause(s.id) },
    { label: "Arrêter", icon: "i-lucide-square", color: "error" as const, disabled: !(isLive(s) || s.state === "paused" || s.state === "queued"), onSelect: () => stop(s.id) },
  ],
  [s.where === "local"
    ? { label: s.state === "queued" ? "Lancer sur le cloud" : "Déplacer vers le cloud", icon: "i-lucide-cloud-upload", disabled: !(isLive(s) || s.state === "paused" || s.state === "queued"), onSelect: () => runOnCloud(s.id) }
    : { label: "Rapatrier sur la machine", icon: "i-lucide-cloud-download", disabled: !(isLive(s) || s.state === "paused"), onSelect: () => repatriate(s.id) }],
];
</script>

<template>
  <ControlCard title="Sessions" :hint="contextInfo ? `Contexte ${contextInfo.label}. Un clic ouvre la session.` : 'Tous contextes. Un clic ouvre la session.'">
    <p v-if="!gw.has('sessions')" class="empty">La liste des sessions arrive avec le cœur : il ne la produit pas encore.</p>
    <p v-else-if="!sessions.length" class="empty">Aucune session dans ce contexte.</p>
    <div v-for="(g, gi) in groups" v-else :key="g.key" class="grp">
      <h3><i :style="{ background: colorOf(groupBy, g.key, gi) }" />{{ labelOf(groupBy, g.key) }}<small class="num">{{ g.n }} active{{ g.n > 1 ? "s" : "" }} · {{ g.list.length }} au total · {{ usd(g.cost) }}</small></h3>
      <ul class="rows" role="list">
        <li v-for="s in g.list" :key="s.id" class="row" :data-state="s.state">
          <NuxtLink :to="`/sessions/${s.id}`" class="main">
            <span class="what"><b>{{ ACTIVITY_LABEL[s.activity] }}</b><small>{{ s.task || "hors tâche" }} · <span class="mono">{{ s.id }}</span></small></span>
            <span class="ctx">{{ labelOf("context", s.context) }}</span>
            <UBadge :label="CTL_STATE_LABEL[s.state]" :color="CTL_STATE_COLOR[s.state]" variant="subtle" class="st" />
            <span class="meta num">{{ s.where === "cloud" ? "cloud" : "machine" }} · {{ MODEL_LABEL[s.model] }}</span>
            <span class="gauge num" :title="`${s.turns} tours sur ${s.maxTurns}`"><span class="bar2"><span :style="{ width: Math.min(100, (s.turns / s.maxTurns) * 100) + '%' }" /></span>{{ s.turns }}/{{ s.maxTurns }}</span>
            <span class="cost num">{{ usd(s.cost) }}</span>
            <span class="since num">{{ dur(s.startedMin) }}</span>
          </NuxtLink>
          <UDropdownMenu v-if="!gw.live.value" :items="items(s)" :content="{ align: 'end' }"><UButton icon="i-lucide-ellipsis" color="neutral" variant="ghost" size="sm" :aria-label="`Agir sur ${s.id}`" /></UDropdownMenu>
        </li>
      </ul>
    </div>
  </ControlCard>
</template>

<style scoped>
.empty { margin: 0; color: var(--sk-ink3); font-size: 13.5px; }
.grp + .grp { margin-top: 6px; }
h3 { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 0 0 4px; font-size: 13.5px; } h3 i { width: 9px; height: 9px; border-radius: 2px; } h3 small { margin-left: auto; font-weight: 500; font-size: 12px; color: var(--sk-ink3); }
.rows { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--sk-line); }
.row { display: flex; align-items: center; gap: 6px; border-bottom: 1px solid var(--sk-line); }
.main { flex: 1; min-width: 0; display: grid; grid-template-columns: minmax(130px, 1.3fr) 56px 120px minmax(110px, .9fr) 92px 56px 70px; align-items: center; gap: 12px; padding: 10px 4px; color: inherit; text-decoration: none; font-size: 13.5px; }
.main:hover { background: var(--sk-sunk); }
.what { display: flex; flex-direction: column; min-width: 0; } .what small { color: var(--sk-ink3); font-size: 12px; }
.ctx, .meta { color: var(--sk-ink2); font-size: 12.5px; } .st { justify-self: start; }
.gauge { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--sk-ink2); } .bar2 { flex: 1; height: 4px; border-radius: 99px; background: var(--sk-line); overflow: hidden; } .bar2 span { display: block; height: 100%; background: var(--sk-accent); }
.cost, .since { text-align: right; color: var(--sk-ink2); font-size: 12.5px; }
.row[data-state="done"], .row[data-state="failed"], .row[data-state="stopped"] { opacity: .7; }
@media (max-width: 1100px) { .main { grid-template-columns: minmax(0, 1fr) 120px 64px; } .ctx, .meta, .gauge, .since { display: none; } }
@media (max-width: 520px) { .main { grid-template-columns: minmax(0, 1fr) auto; gap: 8px; } .cost { display: none; } }
</style>
