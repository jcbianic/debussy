<script setup lang="ts">
const { gw, system, endTarget, quotaBusy, refreshQuota } = useConsole();
useHead({ title: computed(() => `${gw.has("consumption") ? L.quota.pageWithConsumption : L.quota.page} · ${brandNameOf(gw.snapshot.value)}`) });
// Stratégie, réserve et plafond de sessions sont des leviers partagés avec le panneau de contrôle : une seule source.
const { levers, maxSlots } = useControl();
const toast = useToast();

// Sur un cœur, la sonde est réelle ; en démo, elle est simulée.
async function probe() {
  const receipt = await refreshQuota();
  toast.add(!receipt
    ? { title: "Quota actualisé (simulé)", icon: "i-lucide-check" }
    : receipt.ok
      ? { title: "Quota sondé", icon: "i-lucide-check", color: "success" }
      : { title: "Sonde impossible", description: receipt.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
}
const q = computed(() => system.value.quota);
const a = computed(() => system.value.account);

// Réglages de consommation (simulés) : comment on dépense le quota.
const alertAt = ref(70);
const pauseAt = ref(90);
const atLimit = ref("queue");
const limitActions = [
  { value: "queue", label: "Mettre les nouvelles sessions en file" },
  { value: "stop-build", label: "Arrêter aussi les sessions de build en cours" },
  { value: "notify", label: "Prévenir seulement" },
];

const elapsed = computed(() => (q.value?.sevenDay ? Math.round((1 - q.value.sevenDay.resetsInMin / 10080) * 100) : 0));
const target = computed(() => Math.round((elapsed.value * endTarget.value) / 100));
// Projection si le rythme actuel se poursuit jusqu'à la réinitialisation.
const projected = computed(() => Math.round(((q.value?.sevenDay?.percent ?? 0) / Math.max(elapsed.value, 1)) * 100));
const lvl = (p: number) => (p >= 90 ? "bad" : p >= 70 ? "warn" : "ok");
const save = () => toast.add({ title: "Réglages de quota enregistrés", description: "Écrits dans debussy.toml (simulé).", icon: "i-lucide-check", color: "success" });
</script>

<template>
  <ComingSoon v-if="!q" title="Quota" text="Le cœur ne mesure pas encore le quota de ce compte." />
  <div v-else class="page">
    <header class="bar">
      <div><h1>{{ gw.has("consumption") ? L.quota.pageWithConsumption : L.quota.page }}</h1><p><template v-if="q.probedMin !== null">Sondé il y a {{ Math.round(q.probedMin) }} min sur le compte connecté. </template>La sonde ne consomme pas de quota.</p></div>
      <UButton v-if="gw.can('quota-refresh')" :label="L.quota.probe" icon="i-lucide-refresh-cw" color="neutral" variant="outline" :loading="quotaBusy" @click="probe" />
    </header>

    <section v-if="a" class="acct" aria-label="Compte connecté">
      <UIcon name="i-lucide-user-round" class="size-5" />
      <div><b>{{ a.loggedIn === false ? L.quota.loggedOut : a.email }}</b><small>{{ [a.org, a.plan].filter(Boolean).join(" · ") }}</small></div>
      <UBadge v-if="a.expected && !gw.live.value" :label="L.quota.expected" color="success" variant="subtle" icon="i-lucide-badge-check" />
      <UBadge v-else-if="!a.expected" :label="L.quota.mismatch" color="warning" variant="subtle" icon="i-lucide-triangle-alert" />
      <p v-if="!gw.live.value" class="note">La console refuse de lancer des sessions si le compte connecté n'est pas celui attendu.</p>
    </section>

    <div class="gauges">
      <section v-if="q.fiveHour" class="g" aria-labelledby="g5">
        <h2 id="g5">Fenêtre de 5 h</h2>
        <p class="big num" :data-lvl="lvl(q.fiveHour.percent)">{{ q.fiveHour.percent }} %</p>
        <div class="track"><span class="fill" :data-lvl="lvl(q.fiveHour.percent)" :style="{ width: q.fiveHour.percent + '%' }" /></div>
        <p class="meta num">Se réinitialise dans <b>{{ fmtIn(q.fiveHour.resetsInMin) }}</b> (à {{ q.fiveHour.resetAt }}).</p>
      </section>
      <section v-if="q.sevenDay" class="g" aria-labelledby="g7">
        <h2 id="g7">Fenêtre de 7 jours</h2>
        <p class="big num" :data-lvl="lvl(q.sevenDay.percent)">{{ q.sevenDay.percent }} %</p>
        <div class="track">
          <span class="fill" :data-lvl="lvl(q.sevenDay.percent)" :style="{ width: q.sevenDay.percent + '%' }" />
          <span class="tgt" :style="{ left: target + '%' }" title="Cible à cet instant" />
        </div>
        <p class="meta num">Cible à cet instant <b>{{ target }} %</b> · <b :data-lvl="q.sevenDay.percent > target ? 'warn' : 'ok'">{{ q.sevenDay.percent > target ? `+${q.sevenDay.percent - target} pts d'avance` : "dans le rythme" }}</b>. Se réinitialise dans <b>{{ fmtIn(q.sevenDay.resetsInMin) }}</b> ({{ q.sevenDay.resetAt }}).</p>
        <p v-if="projected > 100" class="proj num" role="status"><UIcon name="i-lucide-triangle-alert" class="size-4" /> À ce rythme, la fenêtre atteindrait {{ projected }} % avant la réinitialisation.</p>
      </section>
    </div>

    <section v-if="!gw.live.value" class="cfg" aria-label="Comment on consomme le quota">
      <div class="cfg-head"><h2>Comment consommer le quota</h2><UButton label="Enregistrer" @click="save" /></div>
      <div class="cols">
        <UFormField label="Stratégie" description="Décide quand une session peut démarrer.">
          <URadioGroup v-model="levers.strategy" :items="STRATEGIES" variant="card" />
        </UFormField>
        <div class="stack">
          <UFormField :label="`Objectif de fin de fenêtre : ${endTarget} %`" description="Détermine la cible. La fenêtre de 7 j vise ce niveau à sa réinitialisation.">
            <USlider v-model="endTarget" :min="50" :max="100" :step="5" />
          </UFormField>
          <UFormField label="Réserve pour l'auto-amélioration" description="Part du quota que les autres workflows ne peuvent pas entamer (session réservée).">
            <UInputNumber v-model="levers.reserve" :min="0" :max="50" :step="5" class="w-40" />
          </UFormField>
          <div class="two">
            <UFormField label="Alerte à" description="Pastille ambre, message à l'humain."><UInputNumber v-model="alertAt" :min="50" :max="95" class="w-32" /></UFormField>
            <UFormField label="Pause des nouvelles sessions à" description="Au-delà, rien ne démarre."><UInputNumber v-model="pauseAt" :min="60" :max="100" class="w-32" /></UFormField>
          </div>
          <UFormField label="Quand la limite est atteinte"><USelect v-model="atLimit" :items="limitActions" class="w-full max-w-md" /></UFormField>
          <p class="note">Sessions simultanées : {{ maxSlots }} (réglable dans Instance > Général).</p>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.page { padding: 20px 28px 48px; display: flex; flex-direction: column; gap: 22px; }
.bar { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }
h1 { margin: 0; font: var(--sk-title-weight) 26px/1.1 var(--sk-font-display); }
.bar p { margin: 8px 0 0; font-size: 13px; color: var(--sk-ink2); }
h2 { margin: 0; font: 600 12px/1 var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink2); }
.acct { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; padding: 14px 16px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.acct div { display: flex; flex-direction: column; } .acct small { color: var(--sk-ink3); font-size: 12.5px; }
.note { margin: 0; font-size: 12.5px; color: var(--sk-ink3); } .acct .note { margin-left: auto; max-width: 52ch; }
.gauges { display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 16px; }
.g { padding: 18px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); display: flex; flex-direction: column; gap: 12px; }
.big { margin: 0; font: 600 44px/1 var(--sk-font-display); letter-spacing: -.02em; }
.big[data-lvl="warn"] { color: var(--sk-warn); } .big[data-lvl="bad"] { color: var(--sk-bad); }
.track { position: relative; height: 10px; border-radius: 99px; background: var(--sk-sunk); }
.fill { position: absolute; inset: 0 auto 0 0; border-radius: inherit; background: var(--sk-ok); } .fill[data-lvl="warn"] { background: var(--sk-warn); } .fill[data-lvl="bad"] { background: var(--sk-bad); }
.tgt { position: absolute; top: -5px; bottom: -5px; width: 3px; margin-left: -1.5px; border-radius: 2px; background: var(--sk-ink); }
.meta { margin: 0; font-size: 13.5px; color: var(--sk-ink2); } .meta b { color: var(--sk-ink); } .meta b[data-lvl="warn"] { color: var(--sk-warn); }
.proj { display: flex; align-items: center; gap: 8px; margin: 0; padding: 8px 10px; border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-warn) 14%, transparent); color: var(--sk-warn); font-size: 13px; font-weight: 600; }
.cfg { padding-top: 6px; border-top: 1px solid var(--sk-line); }
.cfg-head { display: flex; justify-content: space-between; align-items: center; margin: 16px 0; }
.cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 40px; align-items: start; }
.stack { display: flex; flex-direction: column; gap: 20px; } .two { display: flex; gap: 28px; flex-wrap: wrap; }
</style>
