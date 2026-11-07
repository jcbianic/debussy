<script setup lang="ts">
// À traiter : ce qui demande un geste maintenant. Incidents du cœur, sessions qui attendent l'humain, sessions bloquées,
// budgets et tours presque épuisés. Chaque ligne porte son bouton.
const { gw, attention, nudge, raise } = useControl();
const run = (a: (typeof attention.value)[number]) => {
  if (!a.session) return;
  if (a.action.run === "nudge") nudge(a.session);
  else if (a.action.run === "raise-limit") raise(a.session, a.kind === "budget" ? "budget" : "turns");
};
</script>

<template>
  <ControlCard title="À traiter" hint="Incidents, sessions qui attendent, bloquées, ou à bout de budget ou de tours.">
    <p v-if="!attention.length" class="empty">Rien à traiter pour le moment.</p>
    <ul v-else class="inc" role="list">
      <li v-for="a in attention" :key="a.key" :data-sev="a.sev">
        <span class="sev">{{ a.title }}</span>
        <span class="tx">{{ a.detail }}</span>
        <UButton v-if="a.action.to" :to="a.action.to" :label="a.action.label" size="sm" color="neutral" variant="outline" />
        <UButton v-else-if="!gw.live.value" :label="a.action.label" size="sm" color="neutral" variant="outline" @click="run(a)" />
      </li>
    </ul>
  </ControlCard>
</template>

<style scoped>
.empty { margin: 0; color: var(--sk-ink3); font-size: 13.5px; }
.inc { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--sk-line); }
.inc li { display: grid; grid-template-columns: 180px minmax(0, 1fr) auto; align-items: center; gap: 12px; padding: 10px 4px; border-bottom: 1px solid var(--sk-line); font-size: 13.5px; }
.sev { font: 600 11px var(--sk-font-mono); text-transform: uppercase; letter-spacing: .06em; color: var(--sk-ink3); } li[data-sev="moyen"] .sev { color: var(--sk-warn); } li[data-sev="haut"] .sev { color: var(--sk-bad); }
.tx { color: var(--sk-ink); min-width: 0; }
@media (max-width: 700px) { .inc li { grid-template-columns: minmax(0, 1fr) auto; } .sev { grid-column: 1 / -1; } }
</style>
