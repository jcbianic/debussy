<script setup lang="ts">
// La fiche d'une PR de la release (plan B2c) : étape et raison, CI, issues liées, « Pourquoi ? », TL;DR, revue Guildery, verdict du
// Directeur, sessions, démos et diff, lus au cœur (lecture seule). Les liens GitHub ne sortent que vers https://github.com/.
import { demoName, ghLink, issueUrl, mediaUrl, pullSections, pullUrl, reasonText, stageLabel, pullDayhm, pullDur } from "~/utils/pullView";
const route = useRoute();
const id = computed(() => String(route.params.id));
const n = computed(() => String(route.params.n));
const rel = useReleases();
const P = usePullDetail(() => id.value, () => n.value);
const { detail: d, now } = P;
const R = L.releases.pull;
const release = computed(() => rel.byId(id.value));
const sec = computed(() => (d.value ? pullSections(d.value) : null));
const has = (s: string) => sec.value?.sections.includes(s as never) ?? false;
const pr = computed(() => d.value?.pull);
const why = ref(false);
const canVerdict = computed(() => rel.canRelease("pr-verdict") && pr.value?.state !== "merged" && pr.value?.state !== "closed");
const afterVerdict = () => { P.load(); rel.refresh(); };
let stop: (() => void) | undefined;
let stopList: (() => void) | undefined;
onMounted(() => { stop = P.start(); stopList = rel.poll(id.value); });
onBeforeUnmount(() => { stop?.(); stopList?.(); });
watch([id, n], () => { P.diff.value = null; P.diffError.value = ""; P.detail.value = null; P.load(); });
useHead(() => ({ title: `PR #${n.value} · ${rel.versions.value[id.value] ?? "Release"} · Debussy` }));
const stackLink = computed(() => (d.value?.stackedOn !== undefined ? pullUrl(pr.value?.url, d.value.stackedOn) : undefined));
const whyList = computed(() => d.value?.whyIssues ?? []);
</script>

<template>
  <template v-if="release">
    <ReleaseHead :release="release" gate="build" :card="n" />
    <div v-if="!d" class="r-empty" :role="P.error.value ? 'alert' : 'status'">
      <template v-if="P.missing.value">{{ R.notFound }} · <NuxtLink :to="`/releases/${id}/build`" class="r-link">{{ R.back }}</NuxtLink></template>
      <template v-else-if="P.error.value">{{ R.loadFailed }} : {{ P.error.value }} <button type="button" class="r-btn" data-sm @click="P.load()">{{ L.releases.live.retry }}</button></template>
      <template v-else>{{ R.loading }}</template>
    </div>
    <section v-else class="r-panel">
      <div class="r-phead">
        <div>
          <h2><span class="r-mono">#{{ pr!.n }}</span> {{ pr!.title }}</h2>
          <p><span class="r-pill" data-t="info">{{ stageLabel(pr!.stage) }}</span> {{ reasonText(d.reasonKey, d.reasonArgs, now) }}</p>
        </div>
        <div class="r-row">
          <NuxtLink :to="`/releases/${id}/build`" class="r-btn">{{ R.back }}</NuxtLink>
          <a v-if="ghLink(pr!.url)" :href="ghLink(pr!.url)" target="_blank" rel="noopener noreferrer" class="r-btn">{{ R.github }}</a>
        </div>
      </div>
      <p v-if="sec!.readOnly" class="r-lock" role="note">{{ R.readOnly }}</p>
      <div class="r-pbody">
        <div v-if="has('ci') || pr!.additions !== undefined || d.size" class="r-row" style="gap: 8px; flex-wrap: wrap">
          <span v-if="d.ci" class="r-pill" :data-t="d.ci === 'ok' ? 'ok' : d.ci === 'failing' ? 'bad' : 'info'">{{ R.ci[d.ci] }}</span>
          <span v-if="d.ciFailing?.length" class="r-cap">{{ R.ciFailing }} : {{ d.ciFailing.join(', ') }}</span>
          <span v-if="d.size" class="r-cap">{{ d.size }}</span>
        </div>
        <p v-if="has('stack')" class="r-cap">
          <template v-if="stackLink"><a :href="stackLink" target="_blank" rel="noopener noreferrer" class="r-link">{{ R.branchStack(d.stackedOn!) }}</a></template><template v-else>{{ R.branchStack(d.stackedOn!) }}</template></p>
        <p v-if="has('issues')" class="r-row" style="gap: 8px"><b>{{ R.issues }}</b>
          <template v-for="i in pr!.issues" :key="i"><a v-if="issueUrl(pr!.url, i)" :href="issueUrl(pr!.url, i)" target="_blank" rel="noopener noreferrer" class="r-link r-mono">#{{ i }}</a><span v-else class="r-mono">#{{ i }}</span></template></p>
        <div v-if="has('why')">
          <button type="button" class="r-btn" data-sm :aria-expanded="why" @click="why = !why">{{ R.why }}</button>
          <div v-if="why" class="r-stack" style="margin-top: 8px; gap: 6px">
            <template v-if="whyList.length"><div v-for="w in whyList" :key="w.n"><b class="r-mono">#{{ w.n }}</b> {{ w.title }}
              <ul v-if="w.reason.length" style="margin: 4px 0; padding-left: 1.2rem"><li v-for="(l, k) in w.reason" :key="k">{{ l }}</li></ul><div v-else class="r-cap">{{ R.whyLine }}</div></div></template>
            <span v-else class="r-cap">{{ R.whyNone }}</span>
          </div>
        </div>
        <p v-if="d.tldr"><b>{{ R.tldr }}</b> {{ d.tldr }}</p>
        <p v-else class="r-cap">{{ R.noTldr }}</p>
        <p v-if="d.review"><template v-if="ghLink(d.review.url)"><a :href="ghLink(d.review.url)" target="_blank" rel="noopener noreferrer" class="r-link">{{ R.review }}</a></template><b v-else>{{ R.review }}</b>
          <template v-if="d.review.at"> {{ R.reviewOn(pullDayhm(d.review.at, now)) }}</template> · {{ d.review.verdict }}
          <span v-if="d.review.needsFixes" class="r-pill" data-t="bad">{{ R.reviewFixes }}</span><span v-if="d.review.baseBlocked" class="r-pill" data-t="bad">{{ R.reviewBlocked }}</span></p>
        <ReleasePullVerdict v-if="canVerdict" :id="id" :pr="pr!.n" @done="afterVerdict" />
        <p v-if="d.verdict"><b>{{ R.verdict }}</b> : {{ R.verdictKinds[d.verdict.kind] ?? d.verdict.kind }} {{ R.verdictOn(pullDayhm(d.verdict.at, now)) }} · {{ d.verdict.handled ? R.handled : R.unhandled }}</p>
        <div v-if="has('sessions')"><b>{{ R.sessions }}</b>
          <ul style="margin: 4px 0; padding-left: 1.2rem"><li v-for="s in d.sessions" :key="s.id"><span class="r-mono">{{ s.id }}</span> · {{ R.sessionLine(s.role, s.status, s.startedAt ? pullDur(s.startedAt, now) : '') }}</li></ul></div>
        <div v-if="has('demos')"><b>{{ R.demos }}</b>
          <div class="r-row" style="gap: 12px; flex-wrap: wrap; align-items: flex-start; margin-top: 6px">
            <template v-for="m in d.demos" :key="m.path"><figure v-if="mediaUrl(m.path)" style="margin: 0; display: grid; gap: 4px; max-width: 320px">
              <video v-if="m.kind === 'video'" :src="mediaUrl(m.path)" controls preload="metadata" playsinline style="max-width: 100%" />
              <a v-else :href="mediaUrl(m.path)" target="_blank" rel="noopener noreferrer"><img :src="mediaUrl(m.path)" :alt="demoName(m.path)" loading="lazy" style="max-width: 100%"></a>
              <figcaption class="r-cap">{{ demoName(m.path) }}</figcaption></figure></template></div></div>
        <div><b>{{ R.diff }}</b>
          <div style="margin-top: 6px"><ReleasePullDiff :diff="P.diff.value" :busy="P.diffBusy.value" :error="P.diffError.value" :ctx="P.ctx.value" @load="(c) => P.loadDiff(c)" /></div></div>
      </div>
    </section>
  </template>
  <div v-else class="r-empty">{{ L.card.notFound }} · <NuxtLink to="/releases" class="r-link">{{ L.releases.listCrumb }}</NuxtLink></div>
</template>
