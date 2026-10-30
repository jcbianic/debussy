<script setup lang="ts">
// Post-mortem : rapidité par porte contre les trois dernières releases, journal d'incidents, leçons pour l'auto-amélioration.
import { budgetOf, phasesOf, type Release } from "~/utils/releases";
import { closePostmortem, depositLesson, toggleIncident } from "~/utils/releaseOps";
import { fmtNum } from "~/utils/releaseText";
const props = defineProps<{ release: Release }>();
const R = L.releases.postmortem;
const rel = useReleases();
const s = computed(() => props.release.state);
const b = computed(() => budgetOf(props.release, rel.today.value));
const phases = computed(() => phasesOf(s.value, b.value.days));
const max = computed(() => Math.max(1, ...phases.value.map((p) => Math.max(p.days ?? 0, p.median))));
const down = computed(() => s.value.incidents.reduce((n, x) => n + x.minutes, 0));
const red = computed(() => s.value.ci.rounds.filter((r) => r.result === "red").length);
const running = computed(() => !props.release.merged && !!props.release.startedAt);
const wait = computed(() => (running.value ? 4.2 : 0));
const ro = computed(() => !!props.release.live);
const facts = computed(() => props.release.live?.detail?.facts);
const pm = computed(() => props.release.live?.detail?.postmortem);
const title = ref("");
const add = () => { rel.incident(props.release, title.value); title.value = ""; };
</script>

<template>
  <section class="r-panel">
    <div class="r-phead"><div><h2>{{ R.title }}</h2><p>{{ R.intro }}</p></div>
      <button type="button" class="r-btn" data-k="human" :disabled="ro || !s.publish.done || s.postmortem.closed" @click="closePostmortem(s)">{{ s.postmortem.closed ? R.closed : R.close }}</button></div>
    <div v-if="ro" class="r-pbody">
      <div class="r-vitals" style="width: fit-content; max-width: 100%">
        <div class="r-vit"><span>{{ L.releases.live.cost }}</span><b class="r-mono">{{ fmtNum(facts?.costUsd ?? release.spent) }} $</b><small>{{ L.releases.live.sessions(facts?.sessions ?? 0) }}</small></div>
        <div class="r-vit"><span>{{ R.duration }}</span><b class="r-mono">{{ b.days }} j</b></div>
      </div>
      <p v-if="pm" class="r-cap" style="margin: 0">{{ pm.written ? L.releases.live.postmortemWritten : L.releases.live.postmortemMissing }}<template v-if="pm.archivedAt"> · {{ L.releases.live.archivedAt(pm.archivedAt.slice(0, 10)) }}</template></p>
      <p class="r-cap" style="margin: 0">{{ L.releases.live.noIncidents }}</p>
    </div>
    <div v-else class="r-pbody">
      <div class="r-vitals" style="width: fit-content; max-width: 100%">
        <div class="r-vit"><span>{{ R.duration }}</span><b class="r-mono">{{ b.days }} j</b><small>{{ R.budget(release.budget.days, "j") }}</small></div>
        <div class="r-vit"><span>{{ R.cost }}</span><b class="r-mono">{{ fmtNum(release.spent) }} $</b><small>{{ R.budget(release.budget.usd, "$") }}</small></div>
        <div class="r-vit"><span>{{ R.throughput }}</span><b class="r-mono">{{ running ? "0,6" : "—" }}</b><small>{{ R.throughputMedian }}</small></div>
        <div class="r-vit"><span>{{ R.wait }}</span><b class="r-mono">{{ wait ? `${wait} j` : "—" }}</b><small>{{ R.ofTotal }}</small></div>
        <div class="r-vit"><span>{{ R.ciRed }}</span><b class="r-mono">{{ red }}</b><small>{{ R.roundsLost }}</small></div>
        <div class="r-vit"><span>{{ R.incidents }}</span><b class="r-mono">{{ s.incidents.length }}</b><small>{{ R.minLost(down) }}</small></div>
      </div>
      <div class="r-sec"><h4>{{ R.phases }} · {{ R.phasesHint }}</h4><div class="r-phs">
        <div v-for="p in phases" :key="p.gate" class="r-ph"><span>{{ L.releases.gateName[p.gate] }}</span>
          <div class="r-phb"><i :data-slow="(p.days !== null && p.days > p.median * 1.3) || undefined" :style="{ width: p.days === null ? '0%' : (p.days / max) * 100 + '%' }" /><u :style="{ left: (p.median / max) * 100 + '%' }" :title="R.median(fmtNum(p.median) + ' j')" /></div>
          <span class="r-mono">{{ p.days === null ? "—" : fmtNum(p.days) + " j" }}{{ p.ongoing ? ` (${R.ongoing})` : "" }}</span></div></div></div>
      <div class="r-sec"><div class="r-row" style="justify-content: space-between"><h4>{{ R.journal }}</h4><span class="r-cap">{{ R.openN(s.incidents.filter((x) => x.open).length) }}</span></div>
        <div v-if="s.incidents.length" class="r-list"><div v-for="x in s.incidents" :key="x.id" class="r-li"><span class="r-ic" :data-t="x.open ? 'bad' : 'ok'">{{ x.open ? "!" : "✓" }}</span>
          <div><div class="r-row"><b>{{ x.title }}</b><span class="r-pill" :data-t="x.sev === 'major' ? 'warn' : undefined">{{ x.sev === "major" ? R.major : R.minor }}</span></div>
            <div class="d">{{ x.at }} · {{ R.gateLabel }} {{ L.releases.gateName[x.gate] ?? x.gate }}<template v-if="x.minutes"> · {{ R.minLost(x.minutes) }}</template></div>
            <div v-if="x.cause" class="d">{{ R.cause }} : {{ x.cause }}</div><div v-if="x.response" class="d">{{ R.response }} : {{ x.response }}</div></div>
          <button type="button" class="r-btn" data-sm :disabled="s.postmortem.closed" @click="toggleIncident(s, x.id)">{{ x.open ? R.resolve : R.reopen }}</button></div></div>
        <div v-else class="r-empty">{{ R.none }}</div>
        <form v-if="!s.postmortem.closed" class="r-composer" style="padding: 8px 0 0; border: 0" @submit.prevent="add"><label for="r-inc" class="sr-only">{{ R.incidentLabel }}</label><input id="r-inc" v-model="title" :placeholder="R.newIncident" autocomplete="off"><button type="submit" class="r-btn" data-sm>{{ R.log }}</button></form></div>
      <div class="r-sec"><h4>{{ R.lessons }}</h4><div class="r-list"><div v-for="[id, text] in R.lessonList" :key="id" class="r-li" style="grid-template-columns: minmax(0, 1fr) auto"><span>{{ text }}</span>
        <button type="button" class="r-btn" data-sm :data-k="s.postmortem.lessons[id] ? undefined : 'main'" :disabled="s.postmortem.lessons[id]" @click="depositLesson(s, id)">{{ s.postmortem.lessons[id] ? R.deposited : R.deposit }}</button></div></div></div>
    </div>
  </section>
</template>
