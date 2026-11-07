<script setup lang="ts">
// Incidents (SUP-12) : les entrées du journal d'événements, une par épisode, filtrées (jours, cause, carte) et agrégées par cause et par
// étape, comme `bin/guildery incidents`. De simples entrées : aucun bouton d'acquittement, aucun cycle de vie. Le filtre vit dans l'URL
// (une carte de Supervision y mène avec ?card=<id>).
import type { IncidentFilter, IncidentsView } from "../../../contract-guildery/supervision";
import { INCIDENT_CAUSES } from "../../../contract-guildery/supervision";

useHead({ title: "Incidents · Panneau de contrôle" });
const gw = useGateway();
const route = useRoute();
const router = useRouter();
const filter = computed<IncidentFilter>(() => incidentFilterOf(route.query));
const view = ref<IncidentsView | null>(null);
const error = ref("");
const now = ref(Date.now());
const ALL = "__all";
const dayOptions = [{ value: 1, label: "24 h" }, { value: 7, label: "7 jours" }, { value: 30, label: "30 jours" }, { value: 90, label: "90 jours" }];
const causeOptions = [{ value: ALL, label: "Toutes les causes" }, ...INCIDENT_CAUSES.map((c) => ({ value: c, label: causeLabel(c) }))];
const card = ref(filter.value.card ?? "");

function set(next: IncidentFilter) {
  void router.replace({ path: route.path, query: Object.fromEntries(new URLSearchParams(incidentsQuery(next).slice(1))) });
}
const days = computed({ get: () => filter.value.days ?? INCIDENT_DAYS, set: (d: number) => set({ ...filter.value, days: d }) });
const cause = computed({ get: () => filter.value.cause ?? ALL, set: (c: string) => set({ ...filter.value, cause: c === ALL ? undefined : c }) });
const applyCard = () => set({ ...filter.value, card: card.value.trim() || undefined });
watch(() => filter.value.card, (c) => (card.value = c ?? ""));

async function read() {
  if (!gw.live.value) return;
  try {
    const q = Object.fromEntries(new URLSearchParams(incidentsQuery(filter.value).slice(1)));
    view.value = await gw.get<IncidentsView>("/api/incidents", q);
    now.value = Date.now();
    error.value = "";
  } catch (e) {
    error.value = httpMessage(e);
  }
}
watch(() => route.fullPath, read);
onMounted(read);
const filtered = computed(() => !!(filter.value.cause || filter.value.card || filter.value.board));
</script>

<template>
  <ComingSoon v-if="!gw.live.value" title="Incidents" text="Les incidents se lisent au cœur : cette console n'en a pas (données simulées)." />
  <div v-else class="inc">
    <form class="filters" aria-label="Filtres" @submit.prevent="applyCard">
      <USelect v-model="days" :items="dayOptions" value-key="value" class="days" aria-label="Période" />
      <USelect v-model="cause" :items="causeOptions" value-key="value" class="cause" aria-label="Cause" />
      <UInput v-model="card" placeholder="Carte (id)" class="card" aria-label="Carte" @blur="applyCard" />
      <UButton v-if="filtered" type="button" icon="i-lucide-x" label="Tout voir" color="neutral" variant="ghost" @click="set({ days: filter.days })" />
    </form>
    <p v-if="error" class="err" role="alert">{{ error }}</p>
    <template v-if="view">
      <p class="total"><b class="num">{{ view.n }}</b> incident{{ view.n > 1 ? "s" : "" }} sur {{ view.days === 1 ? "24 h" : `${view.days} jours` }}<span v-if="view.truncated"> · les 200 plus récents listés</span></p>
      <div v-if="view.n" class="aggs">
        <ControlCard title="Par cause" hint="Médiane et 90e centile de la durée, part avec un remède, issues.">
          <table class="agg">
            <thead><tr><th>Cause</th><th>n</th><th>p50</th><th>p90</th><th>remède</th><th>issues</th></tr></thead>
            <tbody>
              <tr v-for="b in view.byCause" :key="b.key">
                <td><NuxtLink :to="`/control/incidents${incidentsQuery({ ...filter, cause: b.key })}`">{{ causeLabel(b.key) }}</NuxtLink></td>
                <td class="num">{{ b.n }}</td><td class="num">{{ durOf(b.p50S) }}</td><td class="num">{{ durOf(b.p90S) }}</td><td class="num">{{ b.remediedPct }} %</td>
                <td class="outs">{{ Object.entries(b.outcomes).map(([o, n]) => `${outcomeLabel(o)} ${n}`).join(" · ") }}</td>
              </tr>
            </tbody>
          </table>
        </ControlCard>
        <ControlCard title="Par étape">
          <table class="agg">
            <thead><tr><th>Étape</th><th>n</th><th>p50</th><th>p90</th></tr></thead>
            <tbody>
              <tr v-for="b in view.byStep" :key="b.key"><td>{{ b.key || "–" }}</td><td class="num">{{ b.n }}</td><td class="num">{{ durOf(b.p50S) }}</td><td class="num">{{ durOf(b.p90S) }}</td></tr>
            </tbody>
          </table>
        </ControlCard>
      </div>
      <ControlIncidentsTable v-if="view.list.length" :incidents="view.list" :now="now" />
      <p v-else class="muted">Aucun incident{{ filtered ? " pour ce filtre" : "" }}.</p>
    </template>
  </div>
</template>

<style scoped>
.inc { display: flex; flex-direction: column; gap: 14px; }
.filters { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.days { min-width: 120px; }
.cause { min-width: 200px; }
.card { min-width: 180px; flex: 0 1 240px; }
.total { margin: 0; font-size: 13px; color: var(--sk-ink2); }
.total b { color: var(--sk-ink); font-size: 15px; }
.aggs { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 12px; }
.agg { width: 100%; border-collapse: collapse; font-size: 12.5px; }
.agg th { text-align: left; font: 600 11px var(--sk-font-ui); color: var(--sk-ink3); padding: 4px 6px; border-bottom: 1px solid var(--sk-line); }
.agg td { padding: 5px 6px; border-bottom: 1px solid var(--sk-line); vertical-align: top; }
.agg a { color: var(--sk-accent); text-decoration: none; }
.agg .outs { color: var(--sk-ink2); }
.num { font-family: var(--sk-font-mono); white-space: nowrap; }
.muted { margin: 0; color: var(--sk-ink3); font-size: 12.5px; }
.err { margin: 0; color: var(--sk-bad); font-size: 13px; }
@media (max-width: 600px) { .agg th:nth-child(4), .agg td:nth-child(4) { display: none; } .agg .outs { font-size: 11.5px; } }
</style>
