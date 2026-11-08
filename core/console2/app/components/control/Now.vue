<script setup lang="ts">
// Temps réel, branché sur le cœur : ce qui tourne, la machine, ce qui demande un geste, et les sessions. Tout vient de ce que le cœur
// mesure ; le modèle, le lieu (machine ou cloud) et la file d'attente n'existent pas dans son contrat et sont dits « à venir ».
import type { SessionRole } from "../../../contract/contract.ts";
const { gw, snap, incidents, system, pressure, agentsOn, agentsOffSince, agentsReason, agentsBusy, agentsSwitch, setAgents, runningSessions, retry } = useConsole();
const core = useSessions();
const nowMs = useState("now", () => Date.now());
const toast = useToast();

const list = computed(() => core.list.value ?? []);
const stats = computed(() => sessionStats(list.value));
const host = computed(() => system.value.host);
const quota = computed(() => system.value.quota);
const slots = computed(() => host.value?.sessions);
const roleColor = (r: SessionRole) => `var(--ch-${(["cadrage", "build", "review", "lecture", "analyse", "autre"].indexOf(r) % 6) + 1})`;
const running = computed(() => list.value.filter((s) => s.state === "running"));
const watch = computed(() => watchItems({
  incidents: incidents.value, cards: snap.value?.cards ?? [], sessions: list.value, agentsSuspended: !agentsOn.value, nowMs: nowMs.value,
  quota: [["5 h", quota.value?.fiveHour?.percent], ["7 j", quota.value?.sevenDay?.percent]].flatMap(([label, percent]) => (percent === undefined ? [] : [{ label: label as string, percent: percent as number }])),
  host: host.value ? { cpu: pressure.value.cpu, mem: pressure.value.mem } : null,
}));
const lvl = (p: number) => (p >= 90 ? "bad" : p >= 70 ? "warn" : "ok");

async function toggle() {
  const r = await setAgents(!agentsOn.value);
  if (r && !r.ok) toast.add({ title: "Le cœur n'a pas changé l'état des agents", description: r.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
}
async function relaunch(task: string) {
  const r = await retry(task);
  toast.add(r.ok ? { title: "Carte relancée", icon: "i-lucide-check", color: "success" } : { title: "Relance refusée", description: r.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
}
</script>

<template>
  <div class="now">
    <ul class="kpis" role="list">
      <li><span class="eb">Sessions en cours</span><b class="big num">{{ runningSessions }}<small v-if="slots"> / {{ slots.max }}</small></b><small>{{ slots ? `${slots.shared} partagés · ${slots.reserved} réservés` : "emplacements : le cœur ne les dit pas" }}<template v-if="slots?.cloud"> · cloud <b data-testid="slots-cloud">{{ slots.cloud.running }} / {{ slots.cloud.max }}</b></template></small></li>
      <li><span class="eb">Quota 5 h</span><b class="big num">{{ quota?.fiveHour ? `${Math.round(quota.fiveHour.percent)} %` : "—" }}</b><small>{{ quota?.fiveHour ? `se renouvelle ${quota.fiveHour.resetAt}` : "non mesuré" }}</small></li>
      <li><span class="eb">Quota 7 j</span><b class="big num">{{ quota?.sevenDay ? `${Math.round(quota.sevenDay.percent)} %` : "—" }}</b><small>{{ quota?.sevenDay ? `cible ${quota.sevenDay.target} % à ce jour` : "non mesuré" }}</small></li>
      <li><span class="eb">Coût des sessions récentes</span><b class="big num">{{ usd(stats.cost) }}</b><small>{{ stats.n }} dernières sessions</small></li>
      <li><span class="eb">Échecs récents</span><b class="big num">{{ stats.failRate === undefined ? "—" : pct(stats.failRate, 0) }}</b><small>{{ stats.failed }} sur {{ stats.done + stats.failed }} terminées</small></li>
    </ul>

    <section v-if="agentsSwitch || !agentsOn" class="kill" :data-off="!agentsOn || undefined" aria-label="Interrupteur d'arrêt">
      <div><b>{{ agentsOn ? "Les agents travaillent" : `Agents suspendus depuis ${agentsOffSince}` }}<template v-if="agentsReason"> ({{ agentsReason }})</template></b><p>{{ agentsOn ? "Suspendre : aucune nouvelle session ne démarre, celles en cours terminent." : "Aucune nouvelle session ne démarre ; celles en cours terminent." }}</p></div>
      <UButton v-if="agentsSwitch" :label="agentsBusy ? '…' : agentsOn ? 'Suspendre' : 'Relancer'" :disabled="agentsBusy" :icon="agentsOn ? 'i-lucide-octagon-pause' : 'i-lucide-play'" :color="agentsOn ? 'error' : 'success'" variant="soft" @click="toggle" />
    </section>

    <div class="two">
      <ControlCard title="Cette machine" :hint="host ? host.name : 'Le cœur ne mesure pas la machine.'">
        <template v-if="host">
          <div class="slots" role="list" aria-label="Emplacements de la machine">
            <span v-for="s in running" :key="s.id" role="listitem" class="slot" :style="{ background: roleColor(s.role) }" :title="`${ROLE_LABEL[s.role]} · ${s.task}`" />
            <span v-for="n in Math.max(0, (slots?.max ?? 0) - running.length)" :key="'f' + n" role="listitem" class="slot free" aria-label="Emplacement libre" />
          </div>
          <p class="leg"><span v-for="r in (['cadrage', 'build', 'review', 'lecture', 'analyse', 'autre'] as const)" :key="r"><i :style="{ background: roleColor(r) }" />{{ ROLE_LABEL[r] }}</span></p>
          <div class="mt"><span>CPU</span><div class="tr"><i :data-lvl="lvl(pressure.cpu)" :style="{ width: pressure.cpu + '%' }" /></div><b class="num">{{ pressure.cpu }} %</b></div>
          <div class="mt"><span>Mémoire</span><div class="tr"><i :data-lvl="lvl(pressure.mem)" :style="{ width: pressure.mem + '%' }" /></div><b class="num">{{ pressure.mem }} %</b></div>
        </template>
        <ControlSensors v-if="host" :sensors="host.sensors" :status="host.sensorsStatus" compact />
        <p class="soon">Cloud, file d'attente et modèle de chaque session : à venir, le cœur ne dit pas où ni avec quoi une session tourne.</p>
      </ControlCard>

      <ControlCard title="À surveiller" hint="Incidents, cartes bloquées, quota, machine, échecs de la dernière heure.">
        <p v-if="!watch.length" class="empty">Rien à traiter pour le moment.</p>
        <ul v-else class="inc" role="list">
          <li v-for="a in watch" :key="a.key" :data-sev="a.sev">
            <span class="sev">{{ a.title }}</span><span class="tx">{{ a.detail }}</span>
            <UButton v-if="a.retry" label="Relancer" size="sm" color="neutral" variant="outline" @click="relaunch(a.retry)" />
            <UButton v-else-if="a.to" :to="a.to" label="Ouvrir" size="sm" color="neutral" variant="outline" />
          </li>
        </ul>
      </ControlCard>
    </div>

    <ControlCard title="Sessions" hint="Les 50 plus récentes. Un clic ouvre la session.">
      <p v-if="!gw.has('sessions')" class="empty">La liste des sessions arrive avec le cœur : il ne la produit pas encore.</p>
      <p v-else-if="core.error.value && !core.list.value" class="empty" role="alert">Les sessions ne sont pas lisibles : {{ core.error.value }}</p>
      <p v-else-if="!core.list.value" class="empty" role="status">Lecture des sessions…</p>
      <p v-else-if="!list.length" class="empty">Aucune session dans le journal du cœur.</p>
      <ul v-else class="rows" role="list">
        <li v-for="s in list" :key="s.id" class="line">
          <NuxtLink :to="`/sessions/${encodeURIComponent(s.id)}`" class="row" :data-state="s.state">
            <span class="id mono">{{ s.id.slice(0, 10) }}</span>
            <span class="what"><b><i class="dot" :style="{ background: roleColor(s.role) }" />{{ ROLE_LABEL[s.role] }}</b><small>{{ s.task }} · profil {{ s.profile }}{{ s.adopted ? " · reprise" : "" }}<template v-if="s.where"> · <span class="where" :data-where="s.where">{{ s.where === "cloud" ? "nuage" : "local" }}</span></template></small></span>
            <UBadge :label="STATE_LABEL[s.state]" :color="STATE_COLOR[s.state]" variant="subtle" />
            <span class="num r">{{ sessionMinutes(s, nowMs) === undefined ? "" : fmtDuration(sessionMinutes(s, nowMs)!) }}</span>
            <span class="num r" title="Coût d'usage mesuré par le cœur">{{ s.usage ? fmtCost(s.usage.costUsd) : "" }}</span>
            <span class="num r">{{ ago(sinceMinutes(s.startedAt, nowMs)) }}</span>
          </NuxtLink>
          <SessionRelocate :session="s" />
        </li>
      </ul>
    </ControlCard>
  </div>
</template>

<style scoped>
.now { display: flex; flex-direction: column; gap: 16px; }
.kpis { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; }
.kpis li { display: flex; flex-direction: column; gap: 4px; padding: 12px 14px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.eb { font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
.big { font: 600 26px/1.1 var(--sk-font-display); letter-spacing: -.02em; } .big small { font-size: 14px; color: var(--sk-ink3); font-weight: 500; }
.kpis small { font-size: 12px; color: var(--sk-ink3); }
.two { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 380px), 1fr)); gap: 16px; align-items: start; }
.line { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 8px; }
.where[data-where="cloud"] { color: var(--sk-accent); }
.slots { display: flex; flex-wrap: wrap; gap: 6px; } .slot { width: 26px; height: 26px; border-radius: 5px; }
.slot.free { background: var(--sk-sunk); border: 1px dashed var(--sk-line2); }
.leg { display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 0; font-size: 12px; color: var(--sk-ink3); } .leg span { display: inline-flex; align-items: center; gap: 5px; } .leg i { width: 9px; height: 9px; border-radius: 2px; }
.mt { display: grid; grid-template-columns: 96px minmax(40px, 1fr) auto; align-items: center; gap: 10px; font-size: 12.5px; color: var(--sk-ink2); } .mt b { color: var(--sk-ink); font-weight: 600; text-align: right; }
.tr { height: 8px; border-radius: 99px; background: var(--sk-sunk); overflow: hidden; } .tr i { display: block; height: 100%; background: var(--sk-ok); } .tr i[data-lvl="warn"] { background: var(--sk-warn); } .tr i[data-lvl="bad"] { background: var(--sk-bad); }
.soon, .empty { margin: 0; color: var(--sk-ink3); font-size: 13px; }
.inc { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--sk-line); }
.inc li { display: grid; grid-template-columns: 150px minmax(0, 1fr) auto; align-items: center; gap: 12px; padding: 10px 4px; border-bottom: 1px solid var(--sk-line); font-size: 13.5px; }
.sev { font: 600 11px var(--sk-font-mono); text-transform: uppercase; letter-spacing: .06em; color: var(--sk-ink3); } li[data-sev="moyen"] .sev { color: var(--sk-warn); } li[data-sev="haut"] .sev { color: var(--sk-bad); }
.tx { min-width: 0; overflow-wrap: anywhere; }
.rows { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--sk-line); }
.row { display: grid; grid-template-columns: 90px minmax(0, 1fr) 110px 80px 70px 100px; align-items: center; gap: 14px; padding: 12px 6px; border-bottom: 1px solid var(--sk-line); color: inherit; text-decoration: none; font-size: 13.5px; } .row:hover { background: var(--sk-sunk); }
.rows :deep(.u-badge), .rows :deep(span[class*="rounded"]) { justify-self: start; }
.id { font-size: 12px; color: var(--sk-ink3); } .what { display: flex; flex-direction: column; min-width: 0; } .what small { color: var(--sk-ink3); font-size: 12px; }
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin-right: 7px; } .r { text-align: right; color: var(--sk-ink2); font-size: 12.5px; }
.kill { display: flex; align-items: center; justify-content: space-between; gap: 20px; padding: 14px 16px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.kill[data-off] { border-color: var(--sk-bad); background: color-mix(in oklab, var(--sk-bad) 10%, var(--sk-raised)); } .kill p { margin: 3px 0 0; font-size: 13px; color: var(--sk-ink2); max-width: 70ch; }
@media (max-width: 900px) { .row { grid-template-columns: 60px 1fr auto; } .r { display: none; } .inc li { grid-template-columns: minmax(0, 1fr) auto; } .sev { grid-column: 1 / -1; } }
</style>
