<script setup lang="ts">
// Quota et machine : toujours visibles à droite du header, détail au clic. Seuils : alerte 70 %, danger 90 %.
// Chaque pastille n'existe que si le cœur fournit l'information. Une troisième, « N commits de retard », n'apparaît que lorsque l'instance est en retard sur origin/main (lag) ; elle mène à Machine.
const { gw, system, pressure, quotaBusy, refreshQuota } = useConsole();
// Sur un cœur, la pastille Machine relit l'échantillon (toutes les 10 s, onglet visible) ; en démo, rien n'est lu.
useHost();
const { view: versions } = useServicesVersions();
const behind = computed(() => lag(versions.value));
const toast = useToast();
const q = computed(() => system.value.quota);
const a = computed(() => system.value.account);
const h = computed(() => system.value.host);
const lvl = (p: number) => (p >= 90 ? "bad" : p >= 70 ? "warn" : "ok");
const qLvl = computed(() => lvl(Math.max(q.value?.fiveHour?.percent ?? 0, q.value?.sevenDay?.percent ?? 0)));
const qText = computed(() => [q.value?.fiveHour?.percent, q.value?.sevenDay?.percent].filter((p) => p !== undefined));
const pLabel = computed(() => ({ ok: "Pression normale", warn: "Pression élevée", critical: "Pression critique" })[pressure.value.level]);

async function probe() {
  const receipt = await refreshQuota();
  if (receipt && !receipt.ok) toast.add({ title: L.quota.probeFailed, description: receipt.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
}
</script>

<template>
  <div class="vitals">
    <NuxtLink v-if="behind" to="/instance/machine" class="chip late" data-lvl="warn" :aria-label="L.services.lagAria(behind.count)">
      <UIcon name="i-lucide-git-pull-request-arrow" class="size-4" /><span class="num">{{ L.services.lag(behind.count) }}</span><b v-if="behind.count !== null" class="n">{{ behind.count }}</b>
    </NuxtLink>
    <UPopover v-if="q" :content="{ align: 'end' }">
      <button type="button" class="chip" :data-lvl="qLvl" :aria-label="L.quota.chip(qText.join(' et '))">
        <UIcon name="i-lucide-gauge" class="size-4" />
        <span v-if="qText.length" class="num"><template v-for="(p, i) in qText" :key="i"><template v-if="i"> · </template><b>{{ p }}</b></template> %</span>
        <span v-else class="num">?</span>
      </button>
      <template #content>
        <div class="pop">
          <header><h2>{{ L.quota.title }}</h2><NuxtLink to="/instance/quota">{{ L.quota.detail }}</NuxtLink></header>
          <!-- Le compte : jamais « attendu » d'office (la passerelle de Guildery ne vérifie aucun compte attendu) ; seul un écart signalé s'affiche. -->
          <p v-if="a" class="acct"><UIcon name="i-lucide-user-round" class="size-4" /><span>{{ a.loggedIn === false ? L.quota.loggedOut : a.email === "compte inconnu" ? L.quota.unknownAccount : a.email }}</span><UIcon v-if="!a.expected" name="i-lucide-triangle-alert" class="size-4 bad" :title="a.mismatch" /></p>
          <p v-if="a && (a.org || a.plan)" class="acct2">{{ [a.org, a.plan].filter(Boolean).join(" · ") }}</p>
          <p v-if="q.error" class="err">{{ q.error }}</p>
          <SideMeter v-if="q.fiveHour" :label="L.quota.fiveHour" :percent="q.fiveHour.percent" :sub="L.quota.left(fmtIn(q.fiveHour.resetsInMin), q.fiveHour.resetAt)" />
          <SideMeter v-if="q.sevenDay" :label="L.quota.sevenDay" :percent="q.sevenDay.percent" :target="q.sevenDay.target" :sub="L.quota.left(fmtIn(q.sevenDay.resetsInMin), q.sevenDay.resetAt)" />
          <p v-if="!q.fiveHour && !q.sevenDay && !q.error" class="err">{{ L.quota.notMeasured }}</p>
          <!-- Sonder = commande `quota-refresh` : proposée seulement si le cœur l'accepte (la passerelle de Guildery lit un cache, n'actualise rien). -->
          <UButton v-if="gw.can('quota-refresh')" :label="L.quota.probe" icon="i-lucide-refresh-cw" size="xs" color="neutral" variant="outline" :loading="quotaBusy" @click="probe" />
        </div>
      </template>
    </UPopover>

    <UPopover v-if="h" :content="{ align: 'end' }">
      <button type="button" class="chip" :data-lvl="pressure.level === 'critical' ? 'bad' : pressure.level" :aria-label="`Machine : processeur ${pressure.cpu} %, mémoire ${pressure.mem} %. ${pLabel}. Ouvrir le détail`">
        <UIcon name="i-lucide-cpu" class="size-4" /><span class="num"><b>{{ pressure.cpu }}</b> · <b>{{ pressure.mem }}</b> %</span>
      </button>
      <template #content>
        <div class="pop">
          <header><h2>Machine</h2><NuxtLink to="/instance/machine">Détail</NuxtLink></header>
          <p class="press" :data-lvl="pressure.level"><i />{{ pLabel }}</p>
          <SideMeter label="CPU" :percent="pressure.cpu" :sub="`${h.cores} cœurs · charge ${h.cpu.load[0]}`" />
          <SideMeter label="Mém" :percent="pressure.mem" :sub="`${h.mem.usedGb} / ${h.mem.totalGb} Go${h.mem.swapGb === undefined ? '' : ` · swap ${h.mem.swapGb} Go`}`" />
          <p v-if="h.sensors?.powerW?.total !== undefined || h.sensors?.tempC?.cpu !== undefined" class="sens num">{{ [h.sensors?.powerW?.total !== undefined && `${h.sensors.powerW.total} W`, h.sensors?.tempC?.cpu !== undefined && `CPU ${Math.round(h.sensors.tempC.cpu)} °C`, h.sensors?.gpu && `GPU ${h.sensors.gpu.percent} %`].filter(Boolean).join(' · ') }}</p>
        </div>
      </template>
    </UPopover>
  </div>
</template>

<style scoped>
.vitals { display: flex; align-items: center; gap: 6px; }
.chip { display: inline-flex; align-items: center; gap: 7px; height: 32px; padding: 0 10px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-surface); color: var(--sk-ink2); font: 12.5px var(--sk-font-mono); cursor: pointer; }
.chip { white-space: nowrap; }
.chip.late { text-decoration: none; } .chip .n { display: none; }
.chip b { font-weight: 600; color: var(--sk-ink); }
.chip:hover { border-color: var(--sk-line2); }
.chip[data-lvl="warn"] { border-color: color-mix(in oklab, var(--sk-warn) 60%, var(--sk-line)); } .chip[data-lvl="warn"] :deep(svg), .chip[data-lvl="warn"] b { color: var(--sk-warn); }
.chip[data-lvl="bad"] { border-color: var(--sk-bad); } .chip[data-lvl="bad"] :deep(svg), .chip[data-lvl="bad"] b { color: var(--sk-bad); }
.pop { --m-ok: var(--sk-ok); --m-warn: var(--sk-warn); --m-bad: var(--sk-bad); --m-ink: var(--sk-ink); --m-ink2: var(--sk-ink2); --m-line: var(--sk-line);
  display: flex; flex-direction: column; gap: 12px; width: 296px; padding: 14px; }
.pop header { display: flex; justify-content: space-between; align-items: baseline; }
.pop h2 { margin: 0; font: 600 11px/1 var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--sk-ink2); }
.pop header a { font-size: 12.5px; color: var(--sk-accent); text-decoration: underline; text-underline-offset: 3px; }
.acct { display: flex; align-items: center; gap: 8px; margin: 0; font-size: 13px; color: var(--sk-ink2); } .acct span { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; } .bad { color: var(--sk-bad); }
.acct2 { margin: -6px 0 0 24px; font-size: 12.5px; color: var(--sk-ink3); }
.err { margin: 0; font-size: 12.5px; color: var(--sk-ink2); }
.press { display: flex; align-items: center; gap: 7px; margin: 0; font-size: 13px; font-weight: 600; } .press i { width: 8px; height: 8px; border-radius: 99px; background: var(--sk-ok); }
.press[data-lvl="warn"] { color: var(--sk-warn); } .press[data-lvl="warn"] i { background: var(--sk-warn); } .press[data-lvl="critical"] { color: var(--sk-bad); } .press[data-lvl="critical"] i { background: var(--sk-bad); }
@media (max-width: 1180px) { .chip[data-lvl="ok"] .num, .chip.late .num { display: none; } .chip.late .n { display: inline; } .chip { padding: 0 8px; } }
.sens { margin: 6px 0 0; font-size: 12px; color: var(--sk-ink3); }
</style>
