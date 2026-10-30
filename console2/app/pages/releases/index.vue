<script setup lang="ts">
// Page Releases : la cadence, l'ordre des releases à venir, le type et le budget de chacune. Réordonner change les numéros de version.
import { DEFAULT_DAYS, budgetOf, gatesFor as gatesOfRelease, hasBudget, isPlanned, isRunning, type Release, type RelType } from "~/utils/releases";
import { fmtNum } from "~/utils/releaseText";
const R = L.releases;
const rel = useReleases();
const filter = ref("");
const flt = ref<HTMLInputElement | null>(null);
const dragging = ref<string | null>(null);
const over = ref<string | null>(null);
const live = computed(() => rel.releases.value.filter((r) => !r.merged));
const shown = computed(() => { const q = filter.value.trim().toLowerCase(); return rel.releases.value.filter((r) => !q || `${rel.versions.value[r.id]} ${r.title} ${R.type[r.type]}`.toLowerCase().includes(q)); });
const planned = computed(() => rel.next());
const first = computed(() => (live.value[0]?.startedAt ? new Date(live.value[0].startedAt) : rel.today.value));
const last = computed(() => rel.schedule.value[live.value.at(-1)!.id]!.end);
const span = computed(() => Math.max(1, (last.value.getTime() - first.value.getTime()) / 86_400_000));
const todayPct = computed(() => Math.round(((rel.today.value.getTime() - first.value.getTime()) / 86_400_000 / span.value) * 1000) / 10);
const totals = computed(() => ({ usd: live.value.reduce((n, r) => n + r.budget.usd, 0), days: live.value.reduce((n, r) => n + r.budget.days, 0) }));
const fillPct = (r: Release) => (isRunning(r) ? Math.round(Math.min(100, budgetOf(r, rel.today.value).pd) * 10) / 10 : 0);
const gatesFor = (r: Release) => (r.merged ? [] : gatesOfRelease(r));
const ro = computed(() => rel.live.value);   // lu au cœur : pas de réordonnancement, de type ni de budget à régler d'ici
const youCount = (r: Release) => (r.merged ? 0 : rel.waiting(r).length);
const where = (r: Release) => { const g = gatesFor(r); const k = g.findIndex((x) => x.status !== "done"); return k < 0 ? R.allGatesPassed : `${k + 1}/${g.length} · ${R.gateName[g[k]!.id]}`; };
const open = (r: Release) => navigateTo(`/releases/${r.id}/${rel.firstGate(r.state)}`);
const edit = (e: Event, id: string, k: "usd" | "days") => rel.setBudget(id, k, +(e.target as HTMLInputElement).value);
const types: RelType[] = ["patch", "minor", "major"];
function onKey(e: KeyboardEvent) { const t = e.target as HTMLElement; if (e.key === "/" && t.tagName !== "INPUT") { e.preventDefault(); flt.value?.focus(); } }
onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
const dragStart = (e: DragEvent, id: string) => { dragging.value = id; e.dataTransfer && (e.dataTransfer.effectAllowed = "move"); try { e.dataTransfer?.setData("text/plain", id); } catch { /* le glisser reste suivi par la page */ } };
const dragOver = (e: DragEvent, id: string) => { if (dragging.value && isPlanned(rel.byId(id)!)) { e.preventDefault(); over.value = id; } };
const drop = (e: DragEvent, id: string) => { e.preventDefault(); if (dragging.value) rel.drop(dragging.value, id); dragging.value = over.value = null; };
</script>

<template>
  <div class="r-head">
    <div class="r-crumbs"><span>{{ L.brand.title }}</span><span>›</span><span>{{ R.listCrumb }}</span></div>
    <div class="r-title"><h1>{{ R.title }}<span v-if="ro" class="r-pill" data-t="info" style="font-size: 12px">{{ R.live.readOnlyShort }}</span></h1>
      <div class="r-vitals" role="group">
        <div class="r-vit"><span>{{ R.upcoming }}</span><b class="r-mono">{{ live.length }}</b><small>{{ R.upcomingSub }}</small></div>
        <div v-if="totals.usd" class="r-vit"><span>{{ R.totalBudget }}</span><b class="r-mono">{{ totals.usd }} $</b><small>{{ totals.days }} j</small></div>
        <div class="r-vit"><span>{{ R.horizon }}</span><b class="r-mono">{{ rel.fmtDate(last) }}</b><small>{{ R.horizonSub }}</small></div>
      </div></div>
  </div>

  <section class="r-tlcard" :aria-label="R.cadence"><h3>{{ R.cadence }} · {{ R.cadenceHint }}</h3>
    <div class="r-tlwrap"><div class="r-tlbar" role="img" :aria-label="R.cadenceAria">
      <div v-for="r in live" :key="r.id" class="r-tlseg" :data-t="r.type" :style="{ flex: `${r.budget.days || DEFAULT_DAYS} 1 0` }"><b>{{ rel.versions.value[r.id] }} · {{ R.type[r.type] }}</b><span>{{ hasBudget(r) ? `${r.budget.days} j · ${r.budget.usd} $` : R.live.noBudget }}</span><i v-if="isRunning(r)" class="fill" :style="{ width: fillPct(r) + '%' }" /></div>
      <i class="r-today" :style="{ left: todayPct + '%' }" :title="R.today" /></div>
    <div class="r-axis"><span>{{ rel.fmtDate(first) }}</span><span style="color: var(--sk-bad)">{{ R.today }} {{ rel.fmtDate(rel.today.value) }}</span><span>{{ rel.fmtDate(last) }}</span></div></div></section>

  <div class="r-search"><label class="r-cap" for="r-flt">{{ R.searchLabel }}</label><input id="r-flt" ref="flt" v-model="filter" type="search" :placeholder="R.searchPlaceholder" autocomplete="off"><span class="r-cap"><kbd class="r-kbd">/</kbd> {{ R.searchHint }}</span></div>

  <div class="r-rlist">
    <div v-for="r in shown" :key="r.id" class="r-rrow" :data-rid="r.id" :data-pin="!isPlanned(r) || undefined" :draggable="isPlanned(r) && !ro" :data-drag="dragging === r.id || undefined" :data-drop="(over === r.id && dragging !== r.id) || undefined"
         @dragstart="isPlanned(r) && dragStart($event, r.id)" @dragover="dragOver($event, r.id)" @drop="drop($event, r.id)" @dragend="dragging = over = null">
      <div class="r-grip"><UIcon v-if="!isPlanned(r)" name="i-lucide-lock" class="size-4" :title="r.merged ? R.pinnedMerged : R.pinnedRunning" />
        <template v-else><button type="button" :aria-label="R.up(rel.versions.value[r.id]!)" :disabled="ro || planned.indexOf(r.id) === 0" @click="rel.move(r.id, -1)">▲</button><button type="button" :aria-label="R.down(rel.versions.value[r.id]!)" :disabled="ro || planned.indexOf(r.id) === planned.length - 1" @click="rel.move(r.id, 1)">▼</button></template></div>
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
    <div v-if="!shown.length" class="r-empty">{{ R.noMatch }}</div>
  </div>
</template>
