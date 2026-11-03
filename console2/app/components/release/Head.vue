<script setup lang="ts">
// En-tête d'une release : fil d'Ariane, changement rapide de release, direction, chiffres, « À toi » et le parcours des portes.
import { GATE_COLUMNS, GATE_ORDER, budgetOf, gatesFor, hasBudget, waitingFor, type Gate, type GateId, type Release } from "~/utils/releases";
import { fmtNum, gateLine, waitingText } from "~/utils/releaseText";
const props = defineProps<{ release: Release; gate: string; card?: string }>();
const R = L.releases;
const rel = useReleases();
const s = computed(() => props.release.state);
const version = computed(() => rel.versions.value[props.release.id] ?? "");
const gates = computed(() => gatesFor(props.release));
const waiting = computed(() => waitingFor(props.release));
const budgeted = computed(() => hasBudget(props.release));
const b = computed(() => budgetOf(props.release, rel.today.value));
const gateOf = (id: string) => gates.value.find((g) => g.id === id) ?? { id, status: "locked", progress: 0, a: 0, b: 0 } as Gate;
const here = (g: Gate) => g.id === props.gate;
const tone = (st: string) => ({ done: "ok", active: "info", you: "you", bad: "bad", locked: "" })[st] ?? "";
const go = (gate: string) => navigateTo(`/releases/${props.release.id}/${gate}`);
const switchTo = (id: string) => navigateTo(`/releases/${id}/${GATE_ORDER.includes(props.gate as GateId) ? props.gate : "build"}`);
const openWaiting = (w: ReturnType<typeof waitingFor>[number]) => { if (w.kind === "grill" && w.n !== undefined) s.value.grillAt = w.n; go(w.gate); };
const paceTone = computed(() => (props.release.merged || !budgeted.value ? "" : b.value.estimated ? "" : b.value.late ? "warn" : "ok"));
const paceText = computed(() => (!budgeted.value ? R.live.noBudget : b.value.estimated ? R.paceEst : b.value.late ? R.paceLate : R.paceOk));
</script>

<template>
  <div class="r-head">
    <div class="r-crumbs"><NuxtLink to="/releases" class="r-link">{{ R.listCrumb }}</NuxtLink><span>›</span><span class="r-mono">{{ version }}</span>
      <template v-if="card"><span>›</span><NuxtLink :to="`/releases/${release.id}/build`" class="r-link">{{ R.gateName.build }}</NuxtLink><span>›</span><span class="r-mono">#{{ card }}</span></template></div>
    <nav class="r-switch" :aria-label="R.switchAria"><span>{{ R.goTo }}</span>
      <button v-for="x in rel.releases.value" :key="x.id" type="button" :aria-current="x.id === release.id" @click="switchTo(x.id)">{{ rel.versions.value[x.id] }}<span class="r-tp" :data-t="x.type">{{ R.typeShort[x.type] }}</span></button>
    </nav>
    <div class="r-title">
      <div style="display: grid; gap: 6px">
        <h1>Release <span class="v">{{ version }}</span><span class="r-tp" :data-t="release.type">{{ R.type[release.type] }}</span>
          <span v-if="release.merged" class="r-pill" data-t="ok">{{ R.status.done }}</span><span v-else class="r-pill" data-t="info"><span class="r-led" />{{ R.branch(version) }}</span></h1>
        <p class="r-dir"><em>{{ R.direction }}</em>{{ s.scope.direction || release.title }}</p>
        <div><UnblockButton :thread="unblockThread('release', version)" :about="`Release ${version}`" /></div>
      </div>
      <div class="r-vitals" role="group">
        <div class="r-vit"><span>{{ R.cards }}</span><b class="r-mono">{{ gateOf('build').b ? `${gateOf('build').a}/${gateOf('build').b}` : "—" }}</b><small>{{ release.live ? R.live.scopeTickets : s.scope.frozen ? R.deliveredWord : R.scopeOpen }}</small></div>
        <div class="r-vit"><span>{{ b.estimated ? R.costEst : R.cost }}</span><b class="r-mono">{{ fmtNum(b.cost) }}{{ budgeted ? ` / ${release.budget.usd}` : "" }} $</b><span v-if="budgeted" class="r-bar"><i :data-tone="b.tone" :style="{ width: Math.min(100, b.pu) + '%' }" /></span></div>
        <div class="r-vit"><span>{{ b.estimated ? R.daysEst : R.days }}</span><b class="r-mono">{{ b.days }}{{ budgeted ? ` / ${release.budget.days}` : "" }} j</b><span v-if="budgeted" class="r-bar"><i :data-tone="b.toneDays" :style="{ width: Math.min(100, b.pd) + '%' }" /></span></div>
        <div class="r-vit"><span>{{ R.pace }}</span><b><span class="r-pill" :data-t="paceTone">{{ paceText }}</span></b><small v-if="budgeted && rel.schedule.value[release.id]">{{ R.endTarget(rel.fmtDate(rel.schedule.value[release.id]!.end)) }}</small></div>
      </div>
    </div>
    <section v-if="waiting.length" class="r-you" :aria-label="R.waitingAria"><h3>{{ R.toYou }} · {{ waiting.length }}</h3>
      <ul><li v-for="(w, i) in waiting" :key="i"><button type="button" @click="openWaiting(w)"><span class="g">{{ R.gateName[w.gate] }}</span><span class="t">{{ waitingText(w, release) }}</span></button></li></ul></section>
    <section v-else class="r-you" data-calm><h3>{{ R.toYou }}</h3>{{ R.nothing }}</section>
    <nav v-if="gates.length" class="r-track" :aria-label="R.gatesAria">
      <template v-for="(col, ci) in GATE_COLUMNS" :key="ci">
        <NuxtLink v-if="col.length === 1" :to="`/releases/${release.id}/${col[0]}`" class="r-gate" :data-st="gateOf(col[0]!).status" :aria-current="here(gateOf(col[0]!))">
          <span class="k"><span class="no">{{ ci + 1 }}</span><span class="r-pill" :data-t="tone(gateOf(col[0]!).status)">{{ R.status[gateOf(col[0]!).status] }}</span></span>
          <span class="n">{{ R.gateName[col[0]!] }}</span><span class="s" :title="gateOf(col[0]!).reason">{{ gateLine(gateOf(col[0]!), s, version) }}</span>
          <span class="r-bar"><i :style="{ width: Math.round(gateOf(col[0]!).progress * 100) + '%' }" /></span></NuxtLink>
        <div v-else class="r-stack"><header><span>{{ R.gate(ci + 1) }}</span><span class="n">{{ R.controls }}</span><span class="s">{{ R.controlsSub }}</span></header>
          <NuxtLink v-for="id in col" :key="id" :to="`/releases/${release.id}/${id}`" class="r-gate" data-mini :data-st="gateOf(id).status" :aria-current="here(gateOf(id))">
            <span class="k"><span class="n">{{ R.gateName[id] }}</span><span class="r-dot" :data-t="tone(gateOf(id).status)" :title="R.status[gateOf(id).status]" /><span class="sr-only">{{ R.status[gateOf(id).status] }}</span></span>
            <span class="s" :title="gateOf(id).reason">{{ gateLine(gateOf(id), s, version) }}</span><span class="r-bar"><i :style="{ width: Math.round(gateOf(id).progress * 100) + '%' }" /></span></NuxtLink></div>
      </template>
    </nav>
  </div>
</template>
