<script setup lang="ts">
useHead({ title: "Machine · Debussy" });
const { system, pressure, gw } = useConsole();
const { levers, setMaxRunning } = useControl();
const host = useHost();
const hist = useHostHistory();
const demo = computed(() => !gw.live.value);
// Mesure du cœur : « mesuré à HH:MM:SS », et l'âge dit si le dernier relevé est périmé.
const at = computed(() => (host.sample.value ? new Date(host.sample.value.at).toLocaleTimeString("fr-FR") : ""));
const toast = useToast();
const h = computed(() => system.value.host);
const label = computed(() => ({ ok: "normale", warn: "élevée", critical: "critique" })[pressure.value.level]);
const maxPressure = ref(80);
// Plafond de sessions : levier partagé avec le panneau de contrôle (une seule source).
const maxRunning = ref(levers.value.maxRunning);
const lvl = (p: number) => (p >= 90 ? "bad" : p >= 70 ? "warn" : "ok");
// Le swap : celui de macmon (utilisé sur total) quand il est là, sinon l'approximation « 8 Go = 100 % ».
const sensed = computed(() => h.value?.sensors?.mem);
const swapPct = computed(() => (sensed.value?.swapTotalGb ? Math.round(((sensed.value.swapUsedGb ?? 0) / sensed.value.swapTotalGb) * 100) : Math.round(((h.value?.mem.swapGb ?? 0) / 8) * 100)));
const slots = computed(() => h.value?.sessions);
// Une session de build en plus : environ 2 cœurs et 2 Go d'après les sessions actuelles.
const next = computed(() => ({ cpu: Math.min(100, pressure.value.cpu + 20), mem: Math.min(100, pressure.value.mem + Math.round((2 / (h.value?.mem.totalGb ?? 1)) * 100)) }));
const nextOk = computed(() => Math.max(next.value.cpu, next.value.mem) <= maxPressure.value);
</script>

<template>
  <ComingSoon v-if="!gw.has('host')" title="Machine" text="La mesure du processeur et de la mémoire arrive avec le cœur : il ne la produit pas encore." />
  <div v-else-if="!h" class="page">
    <header class="bar"><div><h1>Machine</h1></div></header>
    <p v-if="host.error.value" class="m" role="alert">La machine n'est pas lisible : {{ host.error.value }}</p>
    <p v-else class="m" role="status">Mesure de la machine…</p>
  </div>
  <div v-else class="page">
    <header class="bar">
      <div><h1>Machine</h1><p>{{ h.name }} · {{ h.os }} · {{ h.cores }} cœurs. C'est ce qui limite le nombre de sessions en parallèle.<template v-if="!demo && at"> Mesuré à {{ at }}, relu toutes les 10 s.</template></p></div>
      <div class="pr" :data-lvl="pressure.level"><i />Pression {{ label }}</div>
    </header>
    <p v-if="!demo && host.error.value" class="stale" role="alert">Le cœur ne répond plus : ces valeurs datent de {{ at }}. {{ host.error.value }}</p>

    <div class="cards">
      <section class="c"><h2>CPU</h2><p class="big num" :data-lvl="lvl(h.cpu.percent)">{{ h.cpu.percent }} %</p><div class="track"><span :data-lvl="lvl(h.cpu.percent)" :style="{ width: h.cpu.percent + '%' }" /></div><p class="m num">Charge {{ h.cpu.load.join(" · ") }} (1, 5, 15 min)</p></section>
      <section class="c"><h2>Mémoire</h2><p class="big num" :data-lvl="lvl(pressure.mem)">{{ pressure.mem }} %</p><div class="track"><span :data-lvl="lvl(pressure.mem)" :style="{ width: pressure.mem + '%' }" /></div><p class="m num">{{ h.mem.usedGb }} / {{ h.mem.totalGb }} Go utilisés</p></section>
      <section v-if="h.mem.swapGb !== undefined" class="c"><h2>Swap</h2><p class="big num" :data-lvl="lvl(swapPct)">{{ h.mem.swapGb }} Go</p><div class="track"><span :data-lvl="lvl(swapPct)" :style="{ width: swapPct + '%' }" /></div><p class="m num">Un swap qui grossit annonce une pression mémoire.</p></section>
      <section v-if="h.diskFreeGb !== undefined" class="c"><h2>Disque</h2><p class="big num">{{ h.diskFreeGb }} Go</p><div v-if="demo" class="track"><span style="width: 18%" /></div><p class="m num">libres sur le disque du journal du cœur</p></section>
      <section v-if="slots && slots.max > 0" class="c"><h2>Sessions</h2><p class="big num">{{ slots.running }} <small>/ {{ slots.max }}</small></p><div class="track"><span :style="{ width: Math.min(100, (slots.running / Math.max(1, slots.max)) * 100) + '%' }" /></div><p class="m num">en cours / emplacements (réservés : {{ slots.reserved }}, partagés : {{ slots.shared }})</p><PoolSetting class="ps" /></section>
    </div>

    <section aria-labelledby="hh">
      <h2 id="hh">Historique</h2>
      <ControlHostHistory v-model="hist.period.value" :view="hist.view.value" :error="hist.error.value" :missing="hist.missing.value" :served="hist.served.value" />
    </section>

    <ServicesRestart />

    <section v-if="h.sensors || h.sensorsStatus" aria-labelledby="sa">
      <h2 id="sa">Capteurs Apple Silicon</h2>
      <ControlSensors :sensors="h.sensors" :status="h.sensorsStatus" />
    </section>

    <div v-if="demo" class="cols">
      <section aria-labelledby="pp">
        <h2 id="pp">Qui consomme</h2>
        <table class="tbl">
          <thead><tr><th>Processus</th><th>Rôle</th><th class="r">CPU</th><th class="r">Mémoire</th></tr></thead>
          <tbody><tr v-for="p in h.procs" :key="p.id"><th scope="row" class="mono">{{ p.id }}</th><td>{{ p.what }}</td><td class="r num">{{ p.cpu }} %</td><td class="r num">{{ p.memGb.toFixed(1) }} Go</td></tr></tbody>
        </table>
        <p class="m">CPU en % d'un cœur, comme <span class="mono">top</span>.</p>
      </section>

      <section aria-labelledby="pl">
        <h2 id="pl">Limites</h2>
        <div class="stack">
          <p class="hint" :data-ok="nextOk || undefined"><UIcon :name="nextOk ? 'i-lucide-circle-check' : 'i-lucide-triangle-alert'" class="size-4" />
            {{ nextOk ? "Une session de plus tient dans la limite." : `Une session de plus pousserait la machine à ${Math.max(next.cpu, next.mem)} % : au-dessus de la limite.` }}</p>
          <UFormField :label="`Pression maximale avant de ne plus démarrer de session : ${maxPressure} %`" description="Le pire de CPU et mémoire. Au-delà, les nouvelles sessions attendent en file."><USlider v-model="maxPressure" :min="50" :max="95" :step="5" /></UFormField>
          <UFormField label="Sessions simultanées" description="Plafond dur, indépendant de la pression."><UInputNumber v-model="maxRunning" :min="1" :max="12" class="w-40" /></UFormField>
          <UButton label="Enregistrer" class="self-start" @click="setMaxRunning(maxRunning, true); toast.add({ title: 'Limites enregistrées (simulé)', icon: 'i-lucide-check', color: 'success' })" />
        </div>
      </section>
    </div>
    <p v-else class="m">Le cœur ne mesure pas encore ce qui consomme, session par session, et ne règle pas de plafond : ces sections n'apparaissent pas.</p>
  </div>
</template>

<style scoped>
.page { padding: 20px 28px 48px; display: flex; flex-direction: column; gap: 22px; }
.bar { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }
h1 { margin: 0; font: var(--sk-title-weight) 26px/1.1 var(--sk-font-display); } .bar p { margin: 8px 0 0; font-size: 13px; color: var(--sk-ink2); }
h2 { margin: 0 0 12px; font: 600 12px/1 var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink2); }
.pr { display: inline-flex; align-items: center; gap: 8px; height: 30px; padding: 0 14px; border-radius: 99px; background: var(--sk-sunk); font-weight: 600; font-size: 13px; } .pr i { width: 8px; height: 8px; border-radius: 99px; background: var(--sk-ok); }
.pr[data-lvl="warn"] { color: var(--sk-warn); } .pr[data-lvl="warn"] i { background: var(--sk-warn); } .pr[data-lvl="critical"] { color: var(--sk-bad); } .pr[data-lvl="critical"] i { background: var(--sk-bad); }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 14px; }
.c { padding: 16px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); } .c h2 { margin-bottom: 10px; }
.big { margin: 0 0 10px; font: 600 34px/1 var(--sk-font-display); letter-spacing: -.02em; } .big[data-lvl="warn"] { color: var(--sk-warn); } .big[data-lvl="bad"] { color: var(--sk-bad); }
.track { height: 8px; border-radius: 99px; background: var(--sk-sunk); overflow: hidden; } .track span { display: block; height: 100%; background: var(--sk-ok); } .track span[data-lvl="warn"] { background: var(--sk-warn); } .track span[data-lvl="bad"] { background: var(--sk-bad); }
.big small { font-size: 16px; color: var(--sk-ink3); font-weight: 400; }
.note { margin-top: 6px; }
.ps { margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--sk-line); }
.stale { margin: 0; padding: 8px 12px; border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-warn) 14%, transparent); color: var(--sk-warn); font-size: 13px; }
.m { margin: 10px 0 0; font-size: 12.5px; color: var(--sk-ink3); }
.cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(480px, 1fr)); gap: 40px; align-items: start; }
.tbl { width: 100%; border-collapse: collapse; font-size: 13.5px; } .tbl th, .tbl td { padding: 10px 10px 10px 0; text-align: left; border-top: 1px solid var(--sk-line); } .tbl thead th { border-top: 0; font: 600 11.5px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); } .r { text-align: right !important; }
.stack { display: flex; flex-direction: column; gap: 20px; }
.hint { display: flex; align-items: center; gap: 8px; margin: 0; padding: 9px 12px; border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-warn) 14%, transparent); color: var(--sk-warn); font-size: 13px; font-weight: 600; } .hint[data-ok] { background: color-mix(in oklab, var(--sk-ok) 14%, transparent); color: var(--sk-ok); }
</style>
