<script setup lang="ts">
// Coûts & modèles et Échecs sur la consommation réelle du cœur. Honnête sur ce que le cœur ne sait pas encore : le modèle, le lieu et l'activité
// des sessions d'avant leur journalisation sont « inconnu » et comptés comme tels ; le coût n'est celui que des sessions qui en ont un ;
// le quota n'est pas une consommation par session. Ni recommandation (pas d'échantillon, pas de levier) ni levier simulé.
const props = defineProps<{ part: "costs" | "failures" }>();
const { status, error, reload, p, today, available, atLeast, know } = useConsumptionLive();
const cur = computed(() => aggregate(p.value.cur)), prev = computed(() => aggregate(p.value.prev));
const live = computed(() => ({ p: p.value, today: today.value }));
const hasPrev = computed(() => p.value.hasPrev);
type Kpi = { label: string; value: string; d: number | null; upIsBad: boolean; note?: string };
const cps = (a: ReturnType<typeof aggregate>) => (a.ok ? a.cost / a.ok : 0);
const costKpis = computed<Kpi[]>(() => [
  { label: "Coût", value: usd(cur.value.cost, 0), d: hasPrev.value ? delta(cur.value.cost, prev.value.cost) : null, upIsBad: true, note: `connu pour ${cur.value.costed} session${cur.value.costed > 1 ? "s" : ""} sur ${cur.value.n}` },
  { label: "Coût moyen par session réussie", value: cur.value.ok ? usd(cps(cur.value)) : "—", d: hasPrev.value && prev.value.ok ? delta(cps(cur.value), cps(prev.value)) : null, upIsBad: true, note: "coûts connus seulement" },
  { label: "Taux de réussite", value: cur.value.n - cur.value.stopped ? pct(rate(cur.value.ok, cur.value.n - cur.value.stopped), 1) : "—", d: null, upIsBad: false, note: `${cur.value.stopped} session${cur.value.stopped > 1 ? "s" : ""} arrêtée${cur.value.stopped > 1 ? "s" : ""} non comptée${cur.value.stopped > 1 ? "s" : ""}` },
  { label: "Attente moyenne d'un emplacement", value: cur.value.waitKnown ? dur(cur.value.waitTotal / Math.max(1, cur.value.waitKnown)) : "—", d: null, upIsBad: true, note: `mesurée pour ${cur.value.waitKnown} session${cur.value.waitKnown > 1 ? "s" : ""} sur ${cur.value.n}` },
]);
const failKpis = computed<Kpi[]>(() => {
  const counted = cur.value.n - cur.value.stopped, prevCounted = prev.value.n - prev.value.stopped;
  const fr = (a: ReturnType<typeof aggregate>, n: number) => rate(a.fail, n);
  const top = failureCauses(p.value.cur)[0];
  return [
    { label: "Taux d'échec", value: counted ? pct(fr(cur.value, counted), 1) : "—", d: hasPrev.value && prevCounted ? delta(fr(cur.value, counted), fr(prev.value, prevCounted)) : null, upIsBad: true, note: `sessions arrêtées non comptées (${cur.value.stopped})` },
    { label: "Sessions échouées", value: `${nf(cur.value.fail)} sur ${nf(counted)}`, d: hasPrev.value ? delta(cur.value.fail, prev.value.fail) : null, upIsBad: true },
    { label: "Coût des échecs", value: usd(cur.value.failCost, 0), d: null, upIsBad: true, note: "coûts connus seulement" },
    { label: "Cause n° 1", value: top ? causeText(top.cause) : "—", d: null, upIsBad: true, note: top ? `${top.n} échec${top.n > 1 ? "s" : ""}` : undefined },
  ];
});
const kpis = computed(() => (props.part === "costs" ? costKpis.value : failKpis.value));
const unknownModel = computed(() => know.value.n - know.value.model);
</script>

<template>
  <p v-if="status === 'loading'" class="m" role="status">Lecture de la consommation…</p>
  <div v-else-if="status === 'error'" class="m" role="alert">
    <p>La consommation n'est pas lisible : {{ error }}</p>
    <UButton label="Réessayer" icon="i-lucide-refresh-cw" size="sm" color="neutral" variant="outline" @click="reload" />
  </div>
  <div v-else class="hist">
    <p class="note num">
      Historique disponible : {{ atLeast ? "au moins " : "" }}{{ available }} jour{{ available > 1 ? "s" : "" }}. {{ nf(cur.n) }} sessions sur {{ p.span }} jour{{ p.span > 1 ? "s" : "" }}{{ hasPrev ? ", comparées à la période précédente" : ", sans période précédente complète à comparer" }}.
      <template v-if="know.n && know.model < know.n"> Modèle inconnu pour {{ nf(unknownModel) }} sessions, lieu pour {{ nf(know.n - know.place) }}, activité pour {{ nf(know.n - know.activity) }} : le cœur ne le journalisait pas avant.</template>
    </p>
    <p v-if="error" class="note" role="alert">Dernière lecture en échec : {{ error }}. Les chiffres datent de la lecture précédente.</p>

    <ul class="kpis" role="list">
      <li v-for="k in kpis" :key="k.label"><span class="eb">{{ k.label }}</span><b class="big num">{{ k.value }}</b>
        <small v-if="k.d !== null" class="num" :data-tone="Math.abs(k.d) < 0.005 ? 'flat' : (k.d > 0) === k.upIsBad ? 'bad' : 'good'">{{ k.d > 0 ? "▲" : k.d < 0 ? "▼" : "=" }} {{ signedPct(k.d) }} vs période précédente<template v-if="k.note"> · {{ k.note }}</template></small>
        <small v-else>{{ k.note ?? "pas de comparaison" }}</small></li>
    </ul>

    <template v-if="part === 'costs'">
      <ControlTimeCard :live="live" />
      <ComingSoon title="Modèles, placement et quota par jour" :text="`Le modèle est connu pour ${know.model} session${know.model > 1 ? 's' : ''} sur ${know.n} (« default » : le modèle du CLI), le lieu pour ${know.place}. Les comparaisons entre modèles, le placement machine ou cloud et les recommandations arrivent avec les nouvelles sessions. Le quota par jour demande la série des sondes du compte, que la consommation ne fournit pas.`" />
    </template>
    <ControlFailuresCard v-else :live="live" />
  </div>
</template>

<style scoped>
.hist { display: flex; flex-direction: column; gap: 16px; }
.m { margin: 0; color: var(--sk-ink3); font-size: 13.5px; display: flex; gap: 12px; align-items: center; flex-wrap: wrap; } .m p { margin: 0; }
.note { margin: 0; font-size: 12.5px; color: var(--sk-ink3); }
.kpis { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; }
.kpis li { display: flex; flex-direction: column; gap: 4px; padding: 12px 14px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.eb { font: 600 11px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink3); }
.big { font: 600 26px/1.1 var(--sk-font-display); letter-spacing: -.02em; }
small { font-size: 12px; color: var(--sk-ink3); } small[data-tone="bad"] { color: var(--sk-bad); } small[data-tone="good"] { color: var(--sk-ok); }
</style>
