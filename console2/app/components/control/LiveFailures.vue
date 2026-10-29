<script setup lang="ts">
// Échecs, branchée sur le cœur : combien de sessions échouent, par rôle, avec quel message, et ce que ça coûte. Le cœur ne classe pas
// les causes et ne dit pas le lieu : les messages sont montrés tels quels, la classification est « à venir ».
const { incidents } = useConsole();
const core = useSessions();
const nowMs = useState("now", () => Date.now());
const list = computed(() => core.list.value ?? []);
const stats = computed(() => sessionStats(list.value));
const win = computed(() => windowOf(list.value));
const errors = computed(() => errorsByMessage(list.value));
const recent = computed(() => list.value.filter((s) => s.state === "failed").slice(0, 10));
const roles = computed(() => stats.value.byRole.filter((r) => r.failed));
const repeated = computed(() => incidents.value.filter((i) => i.type === "repeated-test-failure"));
</script>

<template>
  <div class="page">
    <p class="note num">{{ win ? `Fenêtre : les ${win.n} dernières sessions, depuis le ${new Date(win.from).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}.` : "Aucune session lue." }}</p>
    <p v-if="core.error.value && !core.list.value" class="note" role="alert">Les sessions ne sont pas lisibles : {{ core.error.value }}</p>
    <ul class="kpis" role="list">
      <li><span class="eb">Taux d'échec</span><b class="big num">{{ stats.failRate === undefined ? "—" : pct(stats.failRate, 1) }}</b><small>des sessions terminées</small></li>
      <li><span class="eb">Sessions échouées</span><b class="big num">{{ stats.failed }}<small> sur {{ stats.done + stats.failed }}</small></b><small>{{ stats.running }} encore en cours</small></li>
      <li><span class="eb">Coût des échecs</span><b class="big num">{{ usd(stats.failCost) }}</b><small>{{ stats.cost ? pct(stats.failCost / stats.cost, 1) : "—" }} du coût</small></li>
    </ul>

    <div class="two">
      <ControlCard title="Échecs par rôle">
        <p v-if="!roles.length" class="empty">Aucun échec dans la fenêtre.</p>
        <table v-else><thead><tr><th>Rôle</th><th class="n">Échecs</th><th class="n">Sessions</th><th class="n">Perdu</th></tr></thead>
          <tbody><tr v-for="r in roles" :key="r.role"><td>{{ ROLE_LABEL[r.role] }}</td><td class="n num">{{ r.failed }}</td><td class="n num">{{ r.n }}</td><td class="n num">{{ usd(r.failCost) }}</td></tr></tbody></table>
      </ControlCard>
      <ControlCard title="Messages d'erreur" hint="Tels que le cœur les donne, regroupés à l'identique.">
        <p v-if="!errors.length" class="empty">Aucun échec dans la fenêtre.</p>
        <ul v-else class="errs" role="list"><li v-for="e in errors" :key="e.message"><span class="msg">{{ e.message }}</span><b class="num">{{ e.n }}</b><small class="num">{{ usd(e.cost) }}</small></li></ul>
      </ControlCard>
    </div>

    <ControlCard title="Échecs récents">
      <p v-if="!recent.length" class="empty">Aucun échec dans la fenêtre.</p>
      <ul v-else class="rc" role="list">
        <li v-for="s in recent" :key="s.id">
          <NuxtLink :to="`/sessions/${encodeURIComponent(s.id)}`" class="row">
            <span class="num when">{{ ago(sinceMinutes(s.finishedAt ?? s.startedAt, nowMs)) }}</span>
            <span class="what"><b>{{ ROLE_LABEL[s.role] }}</b><small>{{ s.task }} · {{ s.error ?? "sans message" }}{{ s.exitCode != null ? ` · code ${s.exitCode}` : "" }}</small></span>
            <small class="num">{{ s.usage ? usd(s.usage.costUsd) : "" }}</small>
          </NuxtLink>
        </li>
      </ul>
    </ControlCard>

    <ControlCard v-if="repeated.length" title="Tests en échec répétés">
      <ul class="errs" role="list"><li v-for="i in repeated" :key="i.key"><NuxtLink :to="`/board/tasks/${i.task}`" class="lk">{{ i.task }}</NuxtLink><small>{{ i.threshold }} échecs de tests ou plus</small></li></ul>
    </ControlCard>

    <ComingSoon title="Machine contre cloud, causes classées" text="Le cœur ne dit ni où une session a tourné ni la cause de son échec (délai, contexte saturé, permission…). Ces vues arrivent avec la capacité de consommation." />
  </div>
</template>

<style scoped>
.page { display: flex; flex-direction: column; gap: 16px; }
.note { margin: 0; font-size: 12.5px; color: var(--sk-ink3); } .empty { margin: 0; color: var(--sk-ink3); font-size: 13.5px; }
.kpis { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; }
.kpis li { display: flex; flex-direction: column; gap: 4px; padding: 12px 14px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.eb { font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
.big { font: 600 26px/1.1 var(--sk-font-display); letter-spacing: -.02em; } .big small { font-size: 14px; color: var(--sk-ink3); font-weight: 500; } .kpis small { font-size: 12px; color: var(--sk-ink3); }
.two { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 380px), 1fr)); gap: 16px; align-items: start; }
table { width: 100%; border-collapse: collapse; font-size: 13.5px; } th { text-align: left; font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); padding: 6px 8px; border-bottom: 1px solid var(--sk-line); }
td { padding: 9px 8px; border-bottom: 1px solid var(--sk-line); } .n { text-align: right; }
.errs, .rc { list-style: none; margin: 0; padding: 0; } .errs li { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: 12px; padding: 8px 0; border-top: 1px solid var(--sk-line); font-size: 13.5px; align-items: baseline; }
.msg { overflow-wrap: anywhere; } small { color: var(--sk-ink3); font-size: 12px; }
.row { display: grid; grid-template-columns: 100px minmax(0, 1fr) auto; gap: 14px; align-items: center; padding: 10px 4px; border-top: 1px solid var(--sk-line); color: inherit; text-decoration: none; font-size: 13.5px; } .row:hover { background: var(--sk-sunk); }
.what { display: flex; flex-direction: column; min-width: 0; overflow-wrap: anywhere; } .when { font-size: 12.5px; color: var(--sk-ink2); }
.lk { color: var(--sk-accent); text-decoration: underline; text-underline-offset: 3px; }
</style>
