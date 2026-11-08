<script setup lang="ts">
// Coûts & modèles, branchée sur le cœur : le coût mesuré des sessions récentes, par rôle et par contexte. Le cœur ne dit ni le modèle,
// ni le lieu, ni l'historique par jour : ces cartes sont dites « à venir » plutôt que dérivées de 50 sessions.
import type { SessionRole } from "../../../contract/contract.ts";
const { snap, contexts } = useConsole();
const core = useSessions();
const list = computed(() => core.list.value ?? []);
const stats = computed(() => sessionStats(list.value));
const win = computed(() => windowOf(list.value));
const matrix = computed(() => costByContextRole(list.value, snap.value?.cards ?? []));
const ctxLabel = (id: string) => (id === "inconnu" ? "Carte absente du snapshot" : contexts.value.find((c) => c.id === id)?.label ?? id);
const maxRole = computed(() => Math.max(0.0001, ...stats.value.byRole.map((r) => r.cost)));
const colorOf = (r: SessionRole) => `var(--ch-${(["cadrage", "build", "review", "lecture", "analyse", "autre"].indexOf(r) % 6) + 1})`;
</script>

<template>
  <div class="page">
    <p class="note num">{{ win ? `Fenêtre : les ${win.n} dernières sessions, depuis le ${new Date(win.from).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}.` : "Aucune session lue." }} Le cœur ne conserve pas d'historique par jour.</p>
    <p v-if="core.error.value && !core.list.value" class="note" role="alert">Les sessions ne sont pas lisibles : {{ core.error.value }}</p>
    <ul class="kpis" role="list">
      <li><span class="eb">Coût</span><b class="big num">{{ usd(stats.cost) }}</b><small>{{ stats.n }} sessions</small></li>
      <li><span class="eb">Coût par session réussie</span><b class="big num">{{ stats.costPerOk === undefined ? "—" : usd(stats.costPerOk) }}</b><small>{{ stats.done }} réussies</small></li>
      <li><span class="eb">Part des échecs dans le coût</span><b class="big num">{{ stats.cost ? pct(stats.failCost / stats.cost, 1) : "—" }}</b><small>{{ usd(stats.failCost) }} dépensés en échec</small></li>
    </ul>

    <ControlCard title="Coût par rôle" hint="Cadrage, construction, review… Le modèle de chaque session n'est pas dans le contrat du cœur.">
      <p v-if="!stats.byRole.length" class="empty">Aucune session.</p>
      <ul v-else class="bars" role="list">
        <li v-for="r in stats.byRole" :key="r.role"><span>{{ ROLE_LABEL[r.role] }}</span><span class="mini"><i :style="{ width: (r.cost / maxRole) * 100 + '%', background: colorOf(r.role) }" /></span><b class="num">{{ usd(r.cost) }}</b><small class="num">{{ r.n }} sessions</small></li>
      </ul>
    </ControlCard>

    <ControlCard title="Contexte × rôle" hint="Le contexte est celui de la carte de la tâche.">
      <p v-if="!matrix.length" class="empty">Aucune session.</p>
      <table v-else><thead><tr><th>Contexte</th><th>Rôle</th><th class="n">Sessions</th><th class="n">Coût</th></tr></thead>
        <tbody><tr v-for="m in matrix" :key="m.context + m.role"><td>{{ ctxLabel(m.context) }}</td><td>{{ ROLE_LABEL[m.role] }}</td><td class="n num">{{ m.n }}</td><td class="n num">{{ usd(m.cost) }}</td></tr></tbody></table>
    </ControlCard>

    <div class="soon-row">
      <ComingSoon title="Optimisations repérées" text="Il faut le modèle de chaque session pour savoir où Sonnet suffirait. Le cœur ne le produit pas encore." />
      <ComingSoon title="Coût par jour et par modèle, placement" text="L'historique par jour et le lieu (machine ou cloud) arrivent avec la capacité de consommation du cœur." />
    </div>
  </div>
</template>

<style scoped>
.page { display: flex; flex-direction: column; gap: 16px; }
.note { margin: 0; font-size: 12.5px; color: var(--sk-ink3); } .empty { margin: 0; color: var(--sk-ink3); font-size: 13.5px; }
.kpis { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; }
.kpis li { display: flex; flex-direction: column; gap: 4px; padding: 12px 14px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.eb { font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
.big { font: 600 26px/1.1 var(--sk-font-display); letter-spacing: -.02em; } .kpis small { font-size: 12px; color: var(--sk-ink3); }
.bars { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.bars li { display: grid; grid-template-columns: 130px minmax(60px, 1fr) 80px 90px; align-items: center; gap: 12px; font-size: 13.5px; } .bars small { color: var(--sk-ink3); text-align: right; } .bars b { text-align: right; }
.mini { height: 10px; border-radius: 3px; background: var(--sk-sunk); overflow: hidden; } .mini i { display: block; height: 100%; }
table { width: 100%; border-collapse: collapse; font-size: 13.5px; } th { text-align: left; font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); padding: 6px 8px; border-bottom: 1px solid var(--sk-line); }
td { padding: 9px 8px; border-bottom: 1px solid var(--sk-line); } .n { text-align: right; }
.soon-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 0 16px; } .soon-row :deep(.soon) { margin: 0; max-width: none; }
</style>
