<script setup lang="ts">
// Revue : un constat à la fois, avec son contexte, son diff, sa preuve et des corrections suggérées. Les trois verdicts sont inchangés.
import { buildDone, findingsOpen, gateLocked, reviewDone, type Release, type Verdict } from "~/utils/releases";
import { chooseSuggestion, reviewAnswerCommand, setVerdict } from "~/utils/releaseOps";
import { fmtNum } from "~/utils/releaseText";
const props = defineProps<{ release: Release }>();
const R = L.releases.review;
const s = computed(() => props.release.state);
const rel = useReleases();
const sendRelease = useGrillWrite();
const ro = computed(() => !!props.release.live && !rel.canRelease("review-answer"));   // en direct, les boutons n'existent que si la passerelle sert `review-answer`
const liveMode = computed(() => !!props.release.live && !ro.value);
const locked = computed(() => gateLocked(props.release, "review", !buildDone(s.value)));
const fs = computed(() => s.value.findings);
const i = computed(() => Math.min(s.value.findingAt, Math.max(0, fs.value.length - 1)));
const f = computed(() => fs.value[i.value]);
const go = (k: number) => { if (k >= 0 && k < fs.value.length) s.value.findingAt = k; };
const tone = (sev: string) => (sev === "blocker" ? "bad" : sev === "major" ? "warn" : undefined);
const verdicts = computed(() => (liveMode.value ? ["fix", "issue", "accept", "dig"] : ["fix", "issue", "accept"]) as Verdict[]);
// En direct : on choisit, on ajoute une note, on envoie (comme la v1) ; la réponse revient avec le prochain détail.
const sel = ref<Verdict | null>(null);
const note = ref("");
const busy = ref(false);
const failure = ref("");
watch(() => f.value?.id, () => { sel.value = null; note.value = ""; failure.value = ""; });
const pick = (v: Verdict) => { if (liveMode.value) { sel.value = sel.value === v ? null : v; failure.value = ""; } else if (f.value) setVerdict(f.value, v); };
const pressed = (v: Verdict) => (liveMode.value ? (sel.value ?? f.value?.verdict) === v : f.value?.verdict === v);
async function sendAnswer() {
  if (!f.value || !sel.value || busy.value) return;
  busy.value = true; failure.value = "";
  const r = await sendRelease(reviewAnswerCommand(props.release.id, f.value.id, sel.value, note.value));
  busy.value = false;
  if (!r.ok) { failure.value = r.error.message; return; }
  sel.value = null; note.value = "";
  await rel.refresh(); await rel.loadDetail(props.release.id);
}
void fmtNum;
</script>

<template>
  <section class="r-panel">
    <ReleaseLock v-if="locked" :text="L.releases.lock.review" />
    <div class="r-phead"><div><h2>{{ R.title }}</h2><p>{{ R.intro }}</p></div>
      <span class="r-pill" :data-t="locked ? undefined : reviewDone(s) ? 'ok' : 'you'">{{ locked ? R.closed : reviewDone(s) ? R.allDone : R.toTreat(findingsOpen(s)) }}</span></div>
    <div v-if="!f" class="r-empty">{{ R.empty }}</div>
    <div v-else class="r-qa">
      <nav class="r-qnav" :aria-label="R.findings"><button v-for="(x, k) in fs" :key="x.id" type="button" class="r-qn" :aria-current="k === i" @click="go(k)">
        <span class="r-ic" :data-t="x.verdict ? 'ok' : x.sev === 'blocker' ? 'bad' : undefined">{{ x.verdict ? "✓" : "!" }}</span>
        <span class="t">{{ x.title }}<br><span class="r-pill" :data-t="tone(x.sev)" style="margin-top: 3px">{{ R.sev[x.sev] }}</span><span v-if="x.verdict" class="r-cap"> {{ R.verdictText[x.verdict] }}</span></span></button></nav>
      <div class="r-qmain">
        <div class="r-qtop"><span class="r-row"><span class="r-pill" :data-t="tone(f.sev)">{{ R.sev[f.sev] }}</span><span class="r-cap">{{ R.fOf(i + 1, fs.length) }}</span></span>
          <span class="r-row"><button type="button" class="r-btn" data-sm :disabled="i === 0" :aria-label="R.prev" @click="go(i - 1)">←</button><button type="button" class="r-btn" data-sm :disabled="i === fs.length - 1" :aria-label="R.next" @click="go(i + 1)">→</button></span></div>
        <h3>{{ f.title }}</h3>
        <div class="r-sec"><h4>{{ R.context }}</h4><ul class="r-ctxl"><li v-for="c in f.context" :key="c">{{ c }}</li></ul></div>
        <div v-if="f.diff.length" class="r-sec"><h4>{{ R.diff }} · <span class="r-mono">{{ f.file }}</span></h4><ReleaseDiff :lines="f.diff" /></div>
        <div v-if="f.evidence?.length" class="r-sec"><h4>{{ L.releases.live.evidence }}</h4><ul class="r-ctxl"><li v-for="e in f.evidence" :key="e">{{ e }}</li></ul></div>
        <div v-if="f.proof" class="r-sec"><h4>{{ R.proof }}</h4><ReleaseProof :proof="f.proof" /></div>
        <div v-if="f.suggestions.length" class="r-sec"><h4>{{ R.suggestions }}</h4><div class="r-choices">
          <div v-for="sg in f.suggestions" :key="sg.id" class="r-sg"><div><b>{{ sg.label }}</b><small>{{ sg.effect }}</small><ReleaseDiff v-if="sg.patch.length" :lines="sg.patch" /></div>
            <button type="button" class="r-btn" data-sm :data-k="f.chosen === sg.id ? 'main' : undefined" :disabled="locked || ro || liveMode" @click="chooseSuggestion(f, sg.id)">{{ f.chosen === sg.id ? R.chosen : sg.patch.length ? R.apply : R.openFollowUp }}</button></div></div></div>
        <div class="r-qfoot"><div class="r-seg" role="group" :aria-label="R.verdictAria"><button v-for="v in verdicts" :key="v" type="button" :aria-pressed="pressed(v)" :disabled="locked || ro" @click="pick(v)">{{ liveMode ? R.answers[v] : R.verdicts[v] }}</button></div>
          <button v-if="i < fs.length - 1" type="button" class="r-btn" :data-k="f.verdict ? 'main' : undefined" @click="go(i + 1)">{{ f.verdict ? R.following : R.skip }} →</button><span v-else class="r-cap">{{ reviewDone(s) ? R.finished : R.remaining }}</span></div>
        <div v-if="liveMode && sel" class="r-sec"><label for="r-fnote" class="sr-only">{{ R.noteDefault }}</label>
          <textarea id="r-fnote" v-model="note" rows="3" :placeholder="R.notePlaceholder[sel] ?? R.noteDefault" maxlength="3000" style="width: 100%"></textarea>
          <div class="r-row"><button type="button" class="r-btn" data-k="main" :disabled="busy" @click="sendAnswer">{{ busy ? R.sending : R.send }}</button><button type="button" class="r-btn" :disabled="busy" @click="sel = null">{{ R.cancel }}</button></div></div>
        <div v-if="failure" class="r-cap" role="alert" style="color: var(--sk-bad)">{{ R.sendFailed }} : {{ failure }}</div>
        <div v-if="!props.release.live" class="r-diffstat"><span><b class="r-mono">+1 842</b> / <b class="r-mono">−967</b> lignes</span><span>{{ R.debtNet }} <b class="r-mono" style="color: var(--sk-ok)">−310</b></span><span>{{ R.coverage }} <b class="r-mono">+1,2 pt</b></span><span>{{ R.prsRead }}</span></div>
      </div>
    </div>
  </section>
</template>
