<script setup lang="ts">
// Page Releases : la cadence, l'ordre des releases à venir, le type et le budget de chacune. Réordonner change les numéros de version.
import { DEFAULT_DAYS, budgetOf, gatesFor as gatesOfRelease, hasBudget, isPlanned, isRunning, listed, type Release, type RelType } from "~/utils/releases";
import { fmtNum } from "~/utils/releaseText";
import { planAddCommand, type PlanForm } from "~/utils/releasePlan";
import { NEW_NATURES, newReleaseCommand, type NewReleaseForm } from "~/utils/releaseNew";
const R = L.releases;
const rel = useReleases();
const route = useRoute();
const filter = ref("");
const flt = ref<HTMLInputElement | null>(null);
const dragging = ref<string | null>(null);
const over = ref<string | null>(null);
const live = computed(() => rel.releases.value.filter((r) => !r.merged));
const production = rel.production;
const tone = (st: string) => (st === "done" ? "ok" : st === "you" ? "you" : st === "bad" ? "bad" : st === "active" ? "info" : undefined);
// Les fusionnées sont repliées par défaut ; les montrer vit dans l'URL (?fusionnees=1) pour qu'un retour depuis le détail d'une fusionnée les retrouve.
const withMerged = computed(() => route.query.fusionnees === "1");
const mergedCount = computed(() => rel.releases.value.length - live.value.length);
const toggleMerged = () => navigateTo({ path: route.path, query: { ...route.query, fusionnees: withMerged.value ? undefined : "1" } }, { replace: true });
const searching = computed(() => !!filter.value.trim());
const shown = computed(() => listed(rel.releases.value, rel.versions.value, R.type, filter.value, withMerged.value));
const planned = computed(() => rel.next());
const first = computed(() => (live.value[0]?.startedAt ? new Date(live.value[0].startedAt) : rel.today.value));
const last = computed(() => { const l = live.value.at(-1); return l ? rel.schedule.value[l.id]!.end : first.value; });   // sans release : le contexte de production n'a pas de calendrier
const span = computed(() => Math.max(1, (last.value.getTime() - first.value.getTime()) / 86_400_000));
const todayPct = computed(() => Math.round(((rel.today.value.getTime() - first.value.getTime()) / 86_400_000 / span.value) * 1000) / 10);
const totals = computed(() => ({ usd: live.value.reduce((n, r) => n + r.budget.usd, 0), days: live.value.reduce((n, r) => n + r.budget.days, 0) }));
const fillPct = (r: Release) => (isRunning(r) ? Math.round(Math.min(100, budgetOf(r, rel.today.value).pd) * 10) / 10 : 0);
const gatesFor = (r: Release) => (r.merged ? [] : gatesOfRelease(r));
const ro = computed(() => rel.live.value);   // lu au cœur : pas de type ni de budget à régler d'ici
const canOrder = computed(() => !ro.value || rel.ordering.value);   // réordonner : en démo, ou si la passerelle sert release-plan-order
const canAdd = computed(() => ro.value && rel.canRelease("release-plan-add"));
const adding = ref(false);
const form = reactive<PlanForm>({ type: "minor", title: "", direction: "" });
const formError = ref("");
async function submitAdd() {
  const r = planAddCommand(form);
  if ("field" in r) { formError.value = r.field === "title" ? R.live.planAdd.needTitle : R.live.planAdd.needDirection; return; }
  formError.value = "";
  const receipt = await rel.planAdd(r.command);
  if (receipt.ok) { form.title = form.direction = ""; adding.value = false; }
}
const canLaunch = computed(() => ro.value && rel.canRelease("release-new"));
const launching = ref(false);
const nform = reactive<NewReleaseForm>({ nature: "mineure", word: "", text: "", issues: "", note: "" });
const nerror = ref("");
async function submitNew() {
  const r = newReleaseCommand(nform);
  if ("field" in r) { const N = R.live.newRelease; nerror.value = { word: N.needWord, text: N.needDirection, issues: N.needIssues, note: N.needNote }[r.field]; return; }
  nerror.value = "";
  if (!window.confirm(R.live.newRelease.confirm(r.command.version))) return;
  const receipt = await rel.launchRelease(r.command);
  if (receipt.ok) { nform.word = nform.text = nform.issues = nform.note = ""; launching.value = false; }
}
const youCount = (r: Release) => (r.merged ? 0 : rel.waiting(r).length);
const where = (r: Release) => { const g = gatesFor(r); const k = g.findIndex((x) => x.status !== "done"); return k < 0 ? R.allGatesPassed : `${k + 1}/${g.length} · ${R.gateName[g[k]!.id]}`; };
const open = (r: Release) => navigateTo(`/releases/${r.id}/${rel.firstGate(r.state)}`);
const edit = (e: Event, id: string, k: "usd" | "days") => rel.setBudget(id, k, +(e.target as HTMLInputElement).value);
const types: RelType[] = ["patch", "minor", "major"];
function onKey(e: KeyboardEvent) { const t = e.target as HTMLElement; if (e.key === "/" && t.tagName !== "INPUT") { e.preventDefault(); flt.value?.focus(); } }
onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
const dragStart = (e: DragEvent, id: string) => { dragging.value = id; e.dataTransfer && (e.dataTransfer.effectAllowed = "move"); try { e.dataTransfer?.setData("text/plain", id); } catch { /* le glisser reste suivi par la page */ } };
const dragOver = (e: DragEvent, id: string) => { if (canOrder.value && dragging.value && isPlanned(rel.byId(id)!)) { e.preventDefault(); over.value = id; } };
const drop = (e: DragEvent, id: string) => { e.preventDefault(); if (dragging.value) rel.drop(dragging.value, id); dragging.value = over.value = null; };
</script>

<template>
  <div class="r-head">
    <div class="r-crumbs"><span>{{ L.brand.title }}</span><span>›</span><span>{{ R.listCrumb }}</span></div>
    <div class="r-title"><h1>{{ R.title }}<span v-if="ro" class="r-pill" data-t="info" style="font-size: 12px">{{ R.live.readOnlyShort }}</span></h1>
      <div v-if="live.length" class="r-vitals" role="group">
        <div class="r-vit"><span>{{ R.upcoming }}</span><b class="r-mono">{{ live.length }}</b><small>{{ R.upcomingSub }}</small></div>
        <div v-if="totals.usd" class="r-vit"><span>{{ R.totalBudget }}</span><b class="r-mono">{{ totals.usd }} $</b><small>{{ totals.days }} j</small></div>
        <div class="r-vit"><span>{{ R.horizon }}</span><b class="r-mono">{{ rel.fmtDate(last) }}</b><small>{{ R.horizonSub }}</small></div>
      </div></div>
  </div>

  <section v-if="production.length" class="r-tlcard r-prod" :aria-label="R.production.title"><h3>{{ R.production.title }} · {{ R.production.hint }}</h3>
    <div v-for="p in production" :key="p.id" class="r-prow" :data-rid="p.id">
      <div class="r-ttl"><b>{{ p.label }}</b><span>{{ p.repo }}<template v-if="p.base"> · {{ R.production.base(p.base) }}</template></span>
        <span v-if="p.waiting" class="r-pill" data-t="you" style="justify-self: start">{{ R.production.toYou(p.waiting) }}</span></div>
      <ol class="r-train"><li v-for="(s, k) in p.steps" :key="s.id" :data-st="s.status" :title="s.reason">
        <span class="r-cap">{{ R.production.step(k + 1, p.steps.length) }}{{ s.manual ? ` · ${R.production.manual}` : "" }}</span><b>{{ s.label }}</b>
        <span class="r-pill" :data-t="tone(s.status)">{{ R.status[s.status] }}<template v-if="s.total"> · {{ s.total }}</template></span>
        <small v-if="s.reason">{{ s.reason }}</small></li></ol>
    </div>
    <p v-if="!rel.releases.value.length" class="r-cap">{{ R.production.none }}</p>
  </section>

  <section v-if="live.length" class="r-tlcard" :aria-label="R.cadence"><h3>{{ R.cadence }} · {{ R.cadenceHint }}</h3>
    <div class="r-tlwrap"><div class="r-tlbar" role="img" :aria-label="R.cadenceAria">
      <div v-for="r in live" :key="r.id" class="r-tlseg" :data-t="r.type" :style="{ flex: `${r.budget.days || DEFAULT_DAYS} 1 0` }"><b>{{ rel.versions.value[r.id] }} · {{ R.type[r.type] }}</b><span>{{ hasBudget(r) ? `${r.budget.days} j · ${r.budget.usd} $` : R.live.noBudget }}</span><i v-if="isRunning(r)" class="fill" :style="{ width: fillPct(r) + '%' }" /></div>
      <i class="r-today" :style="{ left: todayPct + '%' }" :title="R.today" /></div>
    <div class="r-axis"><span>{{ rel.fmtDate(first) }}</span><span style="color: var(--sk-bad)">{{ R.today }} {{ rel.fmtDate(rel.today.value) }}</span><span>{{ rel.fmtDate(last) }}</span></div></div></section>

  <div class="r-search"><label class="r-cap" for="r-flt">{{ R.searchLabel }}</label><input id="r-flt" ref="flt" v-model="filter" type="search" :placeholder="R.searchPlaceholder" autocomplete="off"><span class="r-cap"><kbd class="r-kbd">/</kbd> {{ R.searchHint }}</span></div>

  <section v-if="canAdd" class="r-tlcard r-planadd" :aria-label="R.live.planAdd.open">
    <button v-if="!adding" type="button" class="r-btn" data-k="main" @click="adding = true">{{ R.live.planAdd.open }}</button>
    <form v-else @submit.prevent="submitAdd" style="display: grid; gap: 8px">
      <div class="r-seg" role="group" :aria-label="R.live.planAdd.nature"><button v-for="k in types" :key="k" type="button" :aria-pressed="form.type === k" @click="form.type = k">{{ R.type[k] }}</button></div>
      <label class="r-cap" for="pa-title">{{ R.live.planAdd.title }}</label>
      <input id="pa-title" v-model="form.title" type="text" maxlength="200" required :placeholder="R.live.planAdd.titlePh" autocomplete="off">
      <label class="r-cap" for="pa-dir">{{ R.live.planAdd.direction }}</label>
      <input id="pa-dir" v-model="form.direction" type="text" maxlength="200" :placeholder="R.live.planAdd.directionPh" autocomplete="off">
      <div v-if="formError" class="r-cap" role="alert" style="color: var(--sk-bad)">{{ formError }}</div>
      <div class="r-act"><button type="submit" class="r-btn" data-k="main" :disabled="rel.planBusy.value">{{ rel.planBusy.value ? R.live.planAdd.sending : R.live.planAdd.submit }}</button>
        <button type="button" class="r-btn" :disabled="rel.planBusy.value" @click="adding = false; formError = ''">{{ R.live.planAdd.cancel }}</button></div>
    </form>
  </section>
  <section v-if="canLaunch" class="r-tlcard r-newrel" :aria-label="R.live.newRelease.open">
    <button v-if="!launching" type="button" class="r-btn" data-k="main" @click="launching = true">{{ R.live.newRelease.open }}</button>
    <form v-else @submit.prevent="submitNew" style="display: grid; gap: 8px">
      <div class="r-seg" role="group" :aria-label="R.live.newRelease.nature"><button v-for="k in NEW_NATURES" :key="k" type="button" :aria-pressed="nform.nature === k" @click="nform.nature = k">{{ k }}</button></div>
      <label class="r-cap" for="nr-word">{{ R.live.newRelease.word }}</label>
      <input id="nr-word" v-model="nform.word" type="text" maxlength="24" required :placeholder="R.live.newRelease.wordPh" autocomplete="off">
      <label class="r-cap" for="nr-dir">{{ R.live.newRelease.direction }}</label>
      <input id="nr-dir" v-model="nform.text" type="text" maxlength="200" :placeholder="R.live.newRelease.directionPh" autocomplete="off">
      <label class="r-cap" for="nr-issues">{{ R.live.newRelease.issues }}</label>
      <input id="nr-issues" v-model="nform.issues" type="text" :placeholder="R.live.newRelease.issuesPh" autocomplete="off">
      <label class="r-cap" for="nr-note">{{ R.live.newRelease.note }}</label>
      <textarea id="nr-note" v-model="nform.note" rows="3" maxlength="3000" />
      <div v-if="nerror" class="r-cap" role="alert" style="color: var(--sk-bad)">{{ nerror }}</div>
      <div class="r-act"><button type="submit" class="r-btn" data-k="main" :disabled="rel.launchBusy.value">{{ rel.launchBusy.value ? R.live.newRelease.sending : R.live.newRelease.submit }}</button>
        <button type="button" class="r-btn" :disabled="rel.launchBusy.value" @click="launching = false; nerror = ''">{{ R.live.newRelease.cancel }}</button></div>
    </form>
  </section>
  <div v-if="rel.launchMessage.value" class="r-cap" role="status" style="margin: 8px 0">{{ rel.launchMessage.value }}</div>
  <div v-if="rel.planError.value" class="r-cap" role="alert" style="color: var(--sk-bad); margin: 8px 0">{{ rel.planError.value }}</div>

  <div class="r-rlist">
    <div v-for="r in shown" :key="r.id" class="r-rrow" :data-rid="r.id" :data-pin="!isPlanned(r) || undefined" :draggable="isPlanned(r) && canOrder && !rel.planBusy.value" :data-drag="dragging === r.id || undefined" :data-drop="(over === r.id && dragging !== r.id) || undefined"
         @dragstart="isPlanned(r) && canOrder && dragStart($event, r.id)" @dragover="dragOver($event, r.id)" @drop="drop($event, r.id)" @dragend="dragging = over = null">
      <div class="r-grip"><UIcon v-if="!isPlanned(r)" name="i-lucide-lock" class="size-4" :title="r.merged ? R.pinnedMerged : R.pinnedRunning" />
        <template v-else><button type="button" :aria-label="R.up(rel.versions.value[r.id]!)" :disabled="!canOrder || rel.planBusy.value || planned.indexOf(r.id) === 0" @click="rel.move(r.id, -1)">▲</button><button type="button" :aria-label="R.down(rel.versions.value[r.id]!)" :disabled="!canOrder || rel.planBusy.value || planned.indexOf(r.id) === planned.length - 1" @click="rel.move(r.id, 1)">▼</button></template></div>
      <div><div class="v">{{ rel.versions.value[r.id] }}</div><span class="r-cap">{{ r.merged ? R.merged : `${rel.fmtDate(rel.schedule.value[r.id]!.start)} → ${rel.fmtDate(rel.schedule.value[r.id]!.end)}` }}</span></div>
      <div class="r-ttl"><b>{{ r.title }}</b><span>{{ r.merged ? R.mergedSub : isRunning(r) ? R.running(where(r)) : R.planned }}</span>
        <span v-if="!r.merged" class="r-frise" aria-hidden="true"><i v-for="g in gatesFor(r)" :key="g.id" :data-st="g.status" /></span>
        <span v-if="youCount(r)" class="r-pill" data-t="you" style="justify-self: start">{{ R.toYouN(youCount(r)) }}</span></div>
      <div class="r-tpsel r-seg" role="group" :aria-label="R.typeOf(rel.versions.value[r.id]!)"><button v-for="k in types" :key="k" type="button" :aria-pressed="r.type === k" :disabled="r.merged || ro" @click="rel.setType(r.id, k)">{{ R.type[k] }}</button></div>
      <div v-if="ro && !hasBudget(r)" class="r-bud" :title="R.live.noBudgetHint"><label>{{ R.budget }}</label><span class="r-mono">{{ fmtNum(budgetOf(r, rel.today.value).cost) }} $ · {{ R.live.noBudget }}</span></div>
      <div v-else class="r-bud"><label :for="`bu-${r.id}`">{{ R.budget }}</label>
        <label><span class="r-mono">{{ budgetOf(r, rel.today.value).estimated ? R.estimated + " " : "" }}{{ fmtNum(budgetOf(r, rel.today.value).cost) }} /</span><input :id="`bu-${r.id}`" type="number" min="1" step="1" :value="r.budget.usd" :disabled="r.merged || ro" :aria-label="R.budgetOf(rel.versions.value[r.id]!)" @change="edit($event, r.id, 'usd')"> {{ R.usd }}</label>
        <span class="r-bar"><i :data-tone="budgetOf(r, rel.today.value).tone" :style="{ width: Math.min(100, budgetOf(r, rel.today.value).pu) + '%' }" /></span></div>
      <div v-if="ro && !hasBudget(r)" class="r-bud"><label>{{ R.delay }}</label><span class="r-mono">{{ budgetOf(r, rel.today.value).days }} j · {{ R.live.noBudget }}</span></div>
      <div v-else class="r-bud"><label :for="`bd-${r.id}`">{{ R.delay }}</label>
        <label><span class="r-mono">{{ budgetOf(r, rel.today.value).estimated ? R.estimated + " " : "" }}{{ budgetOf(r, rel.today.value).days }} /</span><input :id="`bd-${r.id}`" type="number" min="1" step="1" :value="r.budget.days" :disabled="r.merged || ro" :aria-label="R.delayOf(rel.versions.value[r.id]!)" @change="edit($event, r.id, 'days')"> {{ R.daysUnit }}</label>
        <span class="r-bar"><i :data-tone="budgetOf(r, rel.today.value).toneDays" :style="{ width: Math.min(100, budgetOf(r, rel.today.value).pd) + '%' }" /></span></div>
      <div class="r-act"><button type="button" class="r-btn" :data-k="r.merged ? undefined : 'main'" @click="open(r)">{{ r.merged ? R.see : R.open }}</button></div>
    </div>
    <div v-if="searching && !shown.length" class="r-empty">{{ R.noMatch }}</div>
    <div v-if="!searching && !live.length && !production.length" class="r-empty">{{ R.noneRunning }}</div>
  </div>
  <div v-if="mergedCount" class="r-act" style="margin: 8px 0"><button type="button" class="r-btn" :aria-pressed="withMerged" @click="toggleMerged">{{ withMerged ? R.hideMerged : R.showMerged(mergedCount) }}</button></div>
</template>

<style scoped>
.r-prow { display: grid; grid-template-columns: minmax(160px, 1fr) 4fr; gap: 16px; align-items: start; padding: 12px 0; border-top: 1px solid var(--sk-line); }
.r-train { list-style: none; margin: 0; padding: 0; display: grid; grid-auto-flow: column; grid-auto-columns: minmax(130px, 1fr); gap: 10px; }
.r-train li { display: grid; gap: 4px; align-content: start; padding: 8px 10px; border: 1px solid var(--sk-line); border-radius: 8px; }
.r-train li[data-st="locked"] { opacity: 0.8; }
.r-train small { color: var(--sk-ink3); font-size: 12px; overflow-wrap: anywhere; }
@media (max-width: 800px) { .r-prow { grid-template-columns: 1fr; } .r-train { grid-auto-flow: row; } }
</style>
