<script setup lang="ts">
// L'onglet Post-mortem (SUP-16 ; les rapports sont ceux de SUP-17, GET /api/postmortems et /api/postmortems/{id}, contract-guildery/
// postmortems.ts, leur `doc` typé par postmortem-view.ts) : d'un task-master, son rapport une fois retiré (la ligne déduite, ses cartes,
// ce que les faits disent, son mot et ses preuves, le markdown) et les synthèses qui le couvrent ; vivant, rien encore ; retiré sans
// rapport, « en attente » et ce que la vue sait déjà de ses places. Du Board Master, ses synthèses bm-*, leur période, leurs chiffres et
// les rapports qu'elles couvrent. Le markdown est montré en texte (interpolé, jamais v-html).
import type { BmPostmortemReport, TmPostmortemReport } from "../../../contract-guildery/postmortem-view";
import type { SupervisionView } from "../../../contract-guildery/supervision";
import { pmDetail, pmLink, pmRead, pmReportLine, pmRollups, pmStatusBadge, pmWord, postmortemTab, type PmDetail, type PmList } from "~/utils/postmortems";
import { hhmmLocal } from "~/utils/cards";

const props = defineProps<{ view: SupervisionView; id: string }>();
const gw = useGateway();
const isBm = computed(() => props.id === "boardmaster");
const inst = computed(() => props.view.instances.find((i) => i.id === props.id));
const list = ref<PmList | null>(null);
const detail = ref<PmDetail | null>(null);
const detailError = ref("");
const chosen = ref<string | null>(null);
const showMd = ref(false);
const get = <T,>(path: string, query?: Record<string, string>) => gw.get<T>(path, query);

// Un task-master se lit avec `instance` seul : son rapport et les synthèses du Board Master qui le couvrent.
async function load() {
  if (!gw.live.value) return;
  list.value = await pmRead(get, isBm.value ? { kind: "bm" } : { instance: props.id });
  const tab = !isBm.value && inst.value ? postmortemTab(inst.value, list.value, props.id) : null;
  const want = tab?.state === "ready" ? tab.id! : isBm.value && list.value.available ? list.value.list[0]?.id ?? null : null;
  if (want) await open(want);
}
async function open(pid: string) {
  chosen.value = pid;
  const d = await pmDetail(get, pid);
  if ("error" in d) { detail.value = null; detailError.value = d.error; } else { detail.value = d; detailError.value = ""; }
}
watch(() => props.id, () => { detail.value = null; chosen.value = null; list.value = null; void load(); });
onMounted(load);

const state = computed(() => (inst.value && list.value ? postmortemTab(inst.value, list.value, props.id) : null));
const rollups = computed(() => (list.value?.available ? pmRollups(list.value.list) : []));
const report = computed(() => detail.value?.doc ?? null);
const tm = computed(() => (report.value?.kind === "tm" ? (report.value as TmPostmortemReport) : null));
const bm = computed(() => (report.value?.kind === "bm" ? (report.value as BmPostmortemReport) : null));
const word = computed(() => (report.value ? pmWord(report.value) : null));
const OUT: Record<string, string> = { landed: "livrée", close: "fermée", reassigned: "réassignée" };
const day = (iso: string) => new Date(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "short" });
const when = (iso?: string | null) => (iso ? `${day(iso)} ${hhmmLocal(iso)}` : "…");
const span = (from?: string | null, to?: string | null) => (from && to && day(from) === day(to) ? `${when(from)} → ${hhmmLocal(to)}` : `${when(from)} → ${when(to)}`);
const cards = (n: number) => `${n} carte${n > 1 ? "s" : ""}`;
const known = computed(() => (inst.value?.slots ?? []).map((s) => ({ card: s.card, guard: s.endedAt ? `${hhmmLocal(s.assignedAt)} → ${hhmmLocal(s.endedAt)}` : hhmmLocal(s.assignedAt), out: s.outcome ? OUT[s.outcome] ?? s.outcome : "en cours" })));
</script>

<template>
  <div class="pm">
    <p v-if="!list" class="muted">Lecture…</p>

    <!-- Le Board Master : ses synthèses, chacune avec sa période, ses chiffres et les rapports qu'elle couvre -->
    <template v-else-if="isBm">
      <p v-if="!list.available" class="state" role="status"><UIcon name="i-lucide-file-clock" class="size-4" />Pas de synthèse lisible : {{ list.reason }}.</p>
      <p v-else-if="!rollups.length" class="state" role="status"><UIcon name="i-lucide-file-clock" class="size-4" />Aucune synthèse encore : le Board Master en écrit une tous les 5 post-mortems de task-masters scellés.</p>
      <ul v-else class="rolls" role="list">
        <li v-for="r in rollups" :key="r.id" :data-on="chosen === r.id || undefined">
          <div class="rtop">
            <button type="button" class="rid mono" :aria-pressed="chosen === r.id" @click="open(r.id)">{{ r.id }}</button>
            <span class="badge" :data-tone="pmStatusBadge(r.status).tone" :title="pmStatusBadge(r.status).title">{{ pmStatusBadge(r.status).text }}</span>
            <span class="muted num">{{ span(r.from, r.to) }}</span>
            <span class="muted">· {{ r.line }}</span>
          </div>
          <div class="rcov"><span class="muted">couvre</span><NuxtLink v-for="c in r.covers" :key="c.id" class="cov mono" :to="c.to">{{ c.id }}</NuxtLink></div>
        </li>
      </ul>
      <p v-if="list.available && list.truncated" class="muted">Les {{ list.list.length }} plus récentes sur {{ list.n }}.</p>
    </template>

    <!-- Un task-master : vivant, en attente, ou son rapport -->
    <template v-else-if="state">
      <p v-if="state.state !== 'ready'" class="state" role="status" :data-state="state.state"><UIcon :name="state.state === 'live' ? 'i-lucide-activity' : 'i-lucide-file-clock'" class="size-4" />{{ state.text }}</p>
      <section v-if="state.state === 'pending' && known.length" class="known">
        <h3>Ce que la vue sait déjà <span class="tag">déduit</span></h3>
        <div class="tbl" role="table" aria-label="Ses places">
          <div v-for="k in known" :key="k.card" class="tr" role="row"><span class="mono" role="cell">{{ k.card }}</span><span class="num" role="cell">{{ k.guard }}</span><span role="cell"><span class="out">{{ k.out }}</span></span></div>
        </div>
      </section>
    </template>

    <p v-if="detailError" class="err" role="alert">{{ detailError }}</p>

    <article v-if="report && word" class="report">
      <header class="rh">
        <UIcon name="i-lucide-file-text" class="size-4" />
        <b>Post-mortem {{ tm ? `de ${tm.instance}` : report.id }}</b>
        <span v-if="tm" class="muted">· retiré le {{ when(tm.retired_at) }}, {{ cards(tm.slots.length) }}</span>
        <span v-if="bm" class="muted num">· {{ span(bm.period[0], bm.period[1]) }}</span>
        <span class="badge" :data-tone="pmStatusBadge(report.status).tone" :title="pmStatusBadge(report.status).title">{{ pmStatusBadge(report.status).text }}</span>
      </header>
      <p v-if="state?.coveredBy?.length" class="muted">Couvert par la synthèse <NuxtLink v-for="b in state.coveredBy" :key="b" class="cov mono" :to="pmLink('boardmaster')">{{ b }}</NuxtLink> du Board Master.</p>
      <h3>En une ligne <span class="tag">déduit</span></h3>
      <p class="line">{{ pmReportLine(report) }}</p>
      <template v-if="tm">
        <h3>{{ tm.slots.length > 1 ? `Ses ${tm.slots.length} cartes` : "Sa carte" }}</h3>
        <div class="tbl" role="table" aria-label="Ses cartes">
          <div class="tr th" role="row"><span>Carte</span><span>Garde</span><span>Délai</span><span>Incidents</span><span>Issue</span></div>
          <div v-for="s in tm.slots" :key="s.card" class="tr" role="row" :data-out="s.outcome">
            <span class="mono">{{ s.card }}</span>
            <span class="num">{{ hhmmLocal(s.assigned_at) }}{{ s.ended_at ? ` → ${hhmmLocal(s.ended_at)}` : "" }}</span>
            <span class="num">{{ s.lead_h != null ? `${s.lead_h} h` : "—" }}</span>
            <span class="num">{{ s.episodes.length || "—" }}</span>
            <span><span class="out">{{ s.outcome ? OUT[s.outcome] ?? s.outcome : "—" }}</span></span>
          </div>
        </div>
        <template v-if="tm.findings.length">
          <h3>Ce que les faits disent <span class="tag">déduit</span></h3>
          <ul class="finds"><li v-for="f in tm.findings" :key="f.id" :data-kind="f.kind"><b>{{ f.id }} · {{ f.kind === "worked" ? "a marché" : "a moins marché" }}</b> · {{ f.text }} <span class="muted ev">[{{ f.evidence.join(", ") }}]</span></li></ul>
        </template>
      </template>
      <template v-if="bm">
        <template v-if="bm.recurring.length">
          <h3>Ce qui revient</h3>
          <ul class="finds"><li v-for="r in bm.recurring" :key="r.theme"><b>{{ r.theme }}</b> · {{ r.n }} fois · <NuxtLink v-for="i in r.instances" :key="i" class="cov mono" :to="pmLink(i)">{{ i }}</NuxtLink></li></ul>
        </template>
        <template v-if="bm.suggestions.length">
          <h3>Leurs suggestions</h3>
          <ul class="finds"><li v-for="(s, k) in bm.suggestions" :key="k">{{ s.text }} <span class="muted">({{ s.cause }}{{ s.covered_by ? ` · carte ${s.covered_by}` : "" }}) · de {{ s.from.join(", ") }}</span></li></ul>
        </template>
      </template>
      <h3>Son mot</h3>
      <p v-for="(w, k) in word.lines" :key="k" class="j"><span class="sign">{{ w.sign }}</span> {{ w.text }} <span v-if="w.evidence.length" class="muted ev">[{{ w.evidence.join(", ") }}]</span></p>
      <p v-if="word.note" class="muted">{{ word.note }}</p>
      <button type="button" class="mdbtn" :aria-expanded="showMd" @click="showMd = !showMd"><UIcon :name="showMd ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'" class="size-4" />Le rapport complet (markdown)</button>
      <pre v-if="showMd" class="md">{{ detail?.md }}</pre>
    </article>
  </div>
</template>

<style scoped>
.pm { display: flex; flex-direction: column; gap: 10px; font-size: 13px; }
.muted { color: var(--sk-ink3); margin: 0; }
.err { margin: 0; color: var(--sk-bad); }
.state { display: flex; align-items: flex-start; gap: 8px; margin: 0; padding: 8px 12px; border-radius: var(--sk-radius); background: var(--sk-sunk); color: var(--sk-ink2); }
.state > :first-child { flex: none; margin-top: 2px; }
h3 { display: flex; align-items: center; gap: 8px; margin: 6px 0 2px; font: 600 11.5px var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--sk-ink2); }
.tag { padding: 0 6px; border: 1px solid var(--sk-line2); border-radius: 3px; font: 600 10.5px var(--sk-font-mono); color: var(--sk-info, var(--sk-accent)); letter-spacing: .06em; }
.badge { padding: 0 8px; border-radius: 99px; font: 600 11.5px var(--sk-font-mono); background: var(--sk-sunk); color: var(--sk-ink2); }
.badge[data-tone="warn"] { background: color-mix(in oklab, var(--sk-warn) 18%, transparent); color: var(--sk-warn); }
.badge[data-tone="ok"] { background: color-mix(in oklab, var(--sk-ok) 16%, transparent); color: var(--sk-ok); }
.rh { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; }
.line { margin: 0; font-size: 14px; }
.tbl { display: flex; flex-direction: column; }
.tr { display: grid; grid-template-columns: minmax(130px, 1.4fr) 130px 70px 80px 100px; gap: 8px; padding: 6px; border-bottom: 1px solid var(--sk-line); align-items: center; }
.known .tr { grid-template-columns: minmax(130px, 220px) 130px 100px; }
.th { font: 600 11px var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink3); }
.tr[data-out="close"] { background: color-mix(in oklab, var(--sk-warn) 8%, transparent); }
.out { padding: 1px 8px; border: 1px solid var(--sk-line2); border-radius: 99px; font-size: 12px; white-space: nowrap; }
.finds { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 3px; }
.j { margin: 0; }
.mdbtn { align-self: flex-start; display: inline-flex; align-items: center; gap: 4px; margin-top: 4px; border: 0; background: none; color: var(--sk-accent); font: 600 13px var(--sk-font-ui); cursor: pointer; }
.md { margin: 0; padding: 10px 12px; border-radius: var(--sk-radius); background: var(--sk-sunk); font: 12px/1.5 var(--sk-font-mono); white-space: pre-wrap; overflow-wrap: anywhere; max-height: 480px; overflow: auto; }
.rolls { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.rolls li { display: flex; flex-direction: column; gap: 4px; padding: 6px 8px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); }
.rtop, .rcov { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; min-width: 0; }
.rolls li[data-on] { border-color: var(--sk-accent); }
.rid { border: 0; background: none; padding: 0; color: var(--sk-ink); font-weight: 600; cursor: pointer; text-decoration: underline dotted; }
.cov { color: var(--sk-accent); font-size: 12.5px; text-decoration: none; white-space: nowrap; } .cov:hover { text-decoration: underline; }
.cov + .cov { margin-left: 6px; } .rcov .cov + .cov { margin-left: 0; }
.sign { display: inline-block; width: 1.1em; color: var(--sk-ink3); font-weight: 600; }
.ev { font: 11.5px var(--sk-font-mono); overflow-wrap: break-word; }
@media (max-width: 760px) {
  .tr { grid-template-columns: minmax(0, 1fr) auto auto; }
  .tr > :nth-child(3), .tr > :nth-child(4) { display: none; }
  .known .tr { grid-template-columns: minmax(0, 1fr) auto auto; }
}
</style>
