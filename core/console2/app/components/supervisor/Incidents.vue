<script setup lang="ts">
// L'onglet Incidents d'un task-master (SUP-16, P1) : GET /api/incidents?instance=<id> (les incidents des cartes de sa garde nés pendant leur
// place chez lui) sur toute sa garde, 7 ou 30 jours ; cause, carte et issue ; l'agrégat (p50, p90, remédiés, issues) ; l'épisode encore
// ouvert à part (il ne s'écrit au journal qu'à sa fin) ; puis les entrées, chacune se déplie (épisode, fenêtre, remèdes). Relu à chaque
// changement de filtre ; au téléphone, l'étape et les remèdes passent dans la ligne dépliée.
import type { IncidentsView, SupervisionView } from "../../../contract-guildery/supervision";
import { INCIDENT_CAUSES } from "../../../contract-guildery/supervision";
import { hhmmLocal } from "~/utils/cards";

const props = defineProps<{ view: SupervisionView; id: string; now: number }>();
const emit = defineEmits<{ count: [n: number] }>();
const gw = useGateway();
const ALL = "__all";
const span = ref<"garde" | 7 | 30>("garde");
const cause = ref(ALL);
const card = ref(ALL);
const outcome = ref(ALL);
const data = ref<IncidentsView | null>(null);
const error = ref("");
const inst = computed(() => props.view.instances.find((i) => i.id === props.id));
const causeOptions = [{ value: ALL, label: "Cause : toutes" }, ...INCIDENT_CAUSES.map((c) => ({ value: c, label: causeLabel(c) }))];
const cardOptions = computed(() => [{ value: ALL, label: `Carte : ${inst.value?.slots.length ?? 0} cartes` }, ...(inst.value?.slots ?? []).map((s) => ({ value: s.card, label: s.card }))]);
const outcomeOptions = [{ value: ALL, label: "Issue : toutes" }, ...["moved", "cleared", "director-acted", "closed", "superseded"].map((o) => ({ value: o, label: outcomeLabel(o) }))];

async function read() {
  if (!gw.live.value) return;
  const q: Record<string, string> = { instance: props.id, days: String(span.value === "garde" ? INCIDENT_DAYS_MAX : span.value) };
  if (cause.value !== ALL) q.cause = cause.value;
  if (card.value !== ALL) q.card = card.value;
  try {
    data.value = await gw.get<IncidentsView>("/api/incidents", q);
    error.value = "";
    if (cause.value === ALL && card.value === ALL) emit("count", data.value.n);
  } catch (e) {
    error.value = httpMessage(e);
  }
}
watch([() => props.id, span, cause, card], read);
onMounted(read);
const rows = computed(() => incidentRows(data.value?.list ?? [], outcome.value === ALL ? "" : outcome.value, hhmmLocal));
const agg = computed(() => incidentAggregate((data.value?.list ?? []).filter((i) => outcome.value === ALL || i.outcome === outcome.value)));
const open = computed(() => openEpisodes(props.view, props.id, props.now, hhmmLocal).filter((e) => card.value === ALL || e.card === card.value));
const shown = ref<string | null>(null);
</script>

<template>
  <div class="inc">
    <div class="filters">
      <div class="seg" role="group" aria-label="Période">
        <button type="button" :aria-pressed="span === 'garde'" @click="span = 'garde'">Sa garde</button>
        <button type="button" :aria-pressed="span === 7" @click="span = 7">7 j</button>
        <button type="button" :aria-pressed="span === 30" @click="span = 30">30 j</button>
      </div>
      <USelect v-model="cause" :items="causeOptions" value-key="value" size="sm" class="sel" aria-label="Cause" />
      <USelect v-model="card" :items="cardOptions" value-key="value" size="sm" class="sel" aria-label="Carte" />
      <USelect v-model="outcome" :items="outcomeOptions" value-key="value" size="sm" class="sel" aria-label="Issue" />
      <NuxtLink class="lnk" to="/control/incidents">Tous les incidents<UIcon name="i-lucide-arrow-right" class="size-3.5" /></NuxtLink>
    </div>
    <p v-if="error" class="err" role="alert">{{ error }}</p>
    <p class="agg num"><b>{{ agg.n }}</b> incident{{ agg.n > 1 ? "s" : "" }}<span>p50 <b>{{ agg.p50 }}</b></span><span>p90 <b>{{ agg.p90 }}</b></span><span>remédiés <b>{{ agg.remedied }}</b></span><span v-if="agg.outcomes" class="muted">{{ agg.outcomes }}</span></p>
    <p v-for="e in open" :key="e.card + e.cause" class="open" role="status">
      <UIcon name="i-lucide-siren" class="size-4" /><span><b>Épisode ouvert</b> · <span class="mono">{{ e.card }}</span> · <span class="cause">{{ e.cause }}</span> {{ e.text }} <span class="muted">· pas encore au journal : il s'écrit à sa fin</span></span>
    </p>
    <div class="table" role="table" aria-label="Incidents de sa garde">
      <div class="tr th" role="row"><span>Fin</span><span>Carte</span><span>Cause</span><span class="wide">Étape</span><span>Durée</span><span class="wide">Remèdes</span><span>Issue</span><span /></div>
      <template v-for="r in rows" :key="r.key">
        <button type="button" class="tr row" role="row" :aria-expanded="shown === r.key" @click="shown = shown === r.key ? null : r.key">
          <span class="num">{{ r.end }}</span><span class="mono card" :title="r.card"><span class="full">{{ r.card }}</span><span class="short">{{ r.card.split("-").pop() }}</span></span><span><span class="cause" :data-cause="r.causeKey">{{ r.cause }}</span></span>
          <span class="wide">{{ r.step }}</span><span class="num">{{ r.dur }}</span><span class="wide">{{ r.remedies }}</span>
          <span><span class="out">{{ r.outcome }}</span></span><UIcon :name="shown === r.key ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'" class="size-4 chev" />
        </button>
        <dl v-if="shown === r.key" class="more">
          <dt>Épisode</dt><dd class="mono">{{ r.episode || "–" }}</dd>
          <dt>De → à</dt><dd>{{ r.window || "–" }} · étape {{ r.step }}</dd>
          <dt>Remèdes</dt><dd>{{ r.detail.length ? r.detail.join(" ; ") : "aucun" }}</dd>
        </dl>
      </template>
      <p v-if="data && !rows.length" class="muted empty">Aucun incident de sa garde{{ span === "garde" ? "" : ` sur ${span} jours` }}.</p>
    </div>
  </div>
</template>

<style scoped>
.inc { display: flex; flex-direction: column; gap: 10px; font-size: 13px; }
.filters { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.seg { display: inline-flex; padding: 2px; border-radius: var(--sk-radius); background: var(--sk-sunk); }
.seg button { padding: 4px 10px; border: 0; border-radius: calc(var(--sk-radius) - 1px); background: none; color: var(--sk-ink2); font: 500 13px var(--sk-font-ui); cursor: pointer; }
.seg button[aria-pressed="true"] { background: var(--sk-raised); color: var(--sk-ink); font-weight: 600; box-shadow: 0 1px 2px rgb(0 0 0 / .15); }
.sel { min-width: 150px; }
.lnk { margin-left: auto; display: inline-flex; align-items: center; gap: 4px; color: var(--sk-accent); font: 600 13px var(--sk-font-ui); text-decoration: none; }
.err { margin: 0; color: var(--sk-bad); }
.agg { display: flex; flex-wrap: wrap; gap: 4px 18px; margin: 0; padding: 7px 12px; border-radius: var(--sk-radius); background: var(--sk-sunk); color: var(--sk-ink2); }
.agg b { color: var(--sk-ink); }
.open { display: flex; gap: 8px; margin: 0; padding: 8px 12px; border-left: 3px solid var(--sk-warn); border-radius: 3px; background: color-mix(in oklab, var(--sk-warn) 10%, transparent); }
.open > :first-child { flex: none; color: var(--sk-warn); margin-top: 2px; }
.cause { display: inline-block; padding: 1px 8px; border-left: 3px solid var(--sk-warn); border-radius: 3px; background: color-mix(in oklab, var(--sk-warn) 14%, transparent); }
.cause[data-cause="restarts-spent"], .cause[data-cause="blocked"] { border-left-color: var(--sk-bad); background: color-mix(in oklab, var(--sk-bad) 12%, transparent); }
.muted { color: var(--sk-ink3); }
.table { display: flex; flex-direction: column; }
.tr { display: grid; grid-template-columns: 70px minmax(130px, 1.4fr) minmax(130px, 1.3fr) 1fr 80px 1fr 130px 20px; gap: 8px; align-items: center; padding: 7px 6px; border-bottom: 1px solid var(--sk-line); text-align: left; }
.th { font: 600 11px var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink3); border-bottom-color: var(--sk-line2); }
.row { width: 100%; border-left: 0; border-right: 0; border-top: 0; background: none; color: var(--sk-ink); font: inherit; cursor: pointer; }
.row:hover { background: color-mix(in oklab, var(--sk-ink) 4%, transparent); }
.card { font-size: 12.5px; text-decoration: underline dotted var(--sk-ink3); text-underline-offset: 3px; overflow: hidden; text-overflow: ellipsis; }
.out { padding: 1px 8px; border: 1px solid var(--sk-line2); border-radius: 99px; font-size: 12px; white-space: nowrap; }
.chev { color: var(--sk-ink3); }
.more { display: grid; grid-template-columns: auto 1fr; gap: 3px 14px; margin: 0; padding: 8px 12px; background: var(--sk-sunk); border-bottom: 1px solid var(--sk-line); }
.more dt { color: var(--sk-ink3); } .more dd { margin: 0; overflow-wrap: anywhere; }
.empty { margin: 8px 6px; }
.short { display: none; }
@media (max-width: 760px) {
  .tr { grid-template-columns: 44px 30px minmax(0, 1fr) 54px minmax(0, auto) 16px; gap: 6px; }
  .full { display: none; } .short { display: inline; }
  .wide { display: none; }
  .lnk { margin-left: 0; flex-basis: 100%; justify-content: flex-end; }
  .sel { min-width: 0; flex: 1 1 140px; }
}
</style>
