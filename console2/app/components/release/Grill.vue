<script setup lang="ts">
// Grill : une question à la fois, avec les tickets concernés, une suggestion, des réponses et une discussion.
import { LATER, grillHigh, grillDone, isSettled, type Release } from "~/utils/releases";
import { acceptSuggestions, adoptOption, answerQuestion } from "~/utils/releaseOps";
import { canAgree, grillCommand, messageCommand, needsNote, nextOpen, talkLines, type GrillChoice } from "~/utils/grillLive";
const props = defineProps<{ release: Release }>();
const R = L.releases.grill;
const rel = useReleases();
const s = computed(() => props.release.state);
const qs = computed(() => s.value.grill);
const i = computed(() => Math.min(s.value.grillAt, Math.max(0, qs.value.length - 1)));
const q = computed(() => qs.value[i.value]);
const open = computed(() => grillHigh(s.value).filter((x) => !isSettled(x)).length);
const isLive = computed(() => !!props.release.live);   // lu au cœur : les gestes de la démo n'existent pas, les réponses sont des commandes
const writable = computed(() => isLive.value && rel.canRelease("grill-answer"));
const ro = computed(() => isLive.value && !writable.value);   // le cœur ne sert pas l'écriture : on lit seulement
const L2 = R.live;
const sendRelease = useGrillWrite();
const canTalk = computed(() => isLive.value && rel.canRelease("grill-message"));   // le fil libre à Product, s'il est servi
const talk = computed(() => talkLines(props.release.live?.detail?.grill?.discussion, R.me, R.agent));
const live = ref(""), liveBusy = ref(false), liveFb = ref<{ ok: boolean; text: string } | null>(null);
async function sendTalk() {
  if (liveBusy.value) return;
  const built = messageCommand(props.release.id, live.value, { empty: L2.messageEmpty, tooLong: L2.messageTooLong });
  if (!built.ok) { liveFb.value = { ok: false, text: built.error }; return; }
  liveBusy.value = true; liveFb.value = null;
  const receipt = await sendRelease(built.command);
  liveBusy.value = false;
  if (!receipt.ok) { liveFb.value = { ok: false, text: `${L2.failed} : ${receipt.error.message}` }; return; }
  liveFb.value = { ok: true, text: L2.messageSent }; live.value = "";
  await rel.refresh(); await rel.loadDetail(props.release.id);
}
const sel = ref<Record<string, GrillChoice | null>>({});   // le choix en cours, par question
const notes = ref<Record<string, string>>({});
const busy = ref("");
const fb = ref<{ qid: string; ok: boolean; text: string } | null>(null);
const cur = computed(() => (q.value ? sel.value[q.value.id] ?? null : null));
const isVisual = (c: GrillChoice | null) => c === "visual";
const choose = (c: GrillChoice) => { if (q.value && !busy.value) { sel.value = { ...sel.value, [q.value.id]: sel.value[q.value.id] === c ? null : c }; fb.value = null; } };
const cancel = () => { if (q.value) { sel.value = { ...sel.value, [q.value.id]: null }; fb.value = null; } };
async function submit() {
  const x = q.value, c = cur.value;
  if (!x || !c || busy.value) return;
  const built = grillCommand(props.release.id, x, c, notes.value[x.id] ?? "", L2);
  if (!built.ok) { fb.value = { qid: x.id, ok: false, text: built.error }; return; }
  busy.value = x.id; fb.value = null;
  const receipt = await sendRelease(built.command);
  busy.value = "";
  if (!receipt.ok) { fb.value = { qid: x.id, ok: false, text: `${L2.failed} : ${receipt.error.message}` }; return; }
  fb.value = { qid: x.id, ok: true, text: isVisual(c) ? L2.sentVisual : L2.sent };
  sel.value = { ...sel.value, [x.id]: null }; notes.value = { ...notes.value, [x.id]: "" };
  await rel.refresh(); await rel.loadDetail(props.release.id); await nextTick();
  // Une réponse envoyée amène la question ouverte suivante, sur l'état relu (la v1) ; « Montre-moi » n'est pas une réponse : rien ne bouge.
  if (!isVisual(c)) { const at = qs.value.findIndex((y) => y.id === x.id); go(nextOpen(qs.value, at < 0 ? i.value : at)); }
}
const keyLabel = (x: typeof q.value) => (x?.answerKey ? x.options.find((o) => o.key === x.answerKey)?.label ?? ((L2 as Record<string, unknown>)[x.answerKey] as string | undefined) ?? x.answerKey : "");
const msg = ref("");
const msgs = ref<HTMLElement | null>(null);
const go = (k: number) => { if (k >= 0 && k < qs.value.length) s.value.grillAt = k; };
const cardLink = (n: number) => s.value.cards.find((c) => c.issue === n);
const scroll = () => nextTick(() => { if (msgs.value) msgs.value.scrollTop = msgs.value.scrollHeight; });
const send = (t: string) => { const v = t.trim(); if (ro.value || !v || !q.value) return; rel.say(props.release, q.value.id, v, scroll); msg.value = ""; scroll(); };
const pick = (v: string, fromSuggestion = false) => { if (!isLive.value && q.value) answerQuestion(q.value, v, fromSuggestion); };
function keys(e: KeyboardEvent) {
  const el = e.target as HTMLElement | null;
  if (!q.value || e.metaKey || e.ctrlKey || el?.tagName === "INPUT" || el?.tagName === "TEXTAREA") return;
  if (writable.value && q.value.options.length && /^[1-9]$/.test(e.key)) { const o = q.value.options[+e.key - 1]; if (o?.key) choose(o.key); }
  else if (!isLive.value && /^[1-9]$/.test(e.key)) { const k = +e.key - 1; if (k < q.value.options.length) pick(q.value.options[k]!.label, true); else if (k === q.value.options.length) pick(LATER, true); }
  if (e.key === "ArrowRight") go(i.value + 1);
  if (e.key === "ArrowLeft") go(i.value - 1);
}
onMounted(() => window.addEventListener("keydown", keys));
onBeforeUnmount(() => window.removeEventListener("keydown", keys));
</script>

<template>
  <section class="r-panel">
    <ReleaseLock v-if="!s.scope.frozen" :text="L.releases.lock.grill" />
    <div class="r-phead"><div><h2>{{ R.title }}</h2><p>{{ R.intro }}</p></div>
      <div class="r-row"><span class="r-pill" :data-t="open ? 'you' : 'ok'">{{ open ? R.toDecide(open) : R.passed }}</span><button v-if="!isLive && qs.some((x) => !x.answer && x.rec)" type="button" class="r-btn" data-sm @click="acceptSuggestions(s)">{{ R.acceptAll }}</button></div></div>
    <div v-if="!s.scope.frozen" class="r-empty">{{ R.freezeFirst }}</div>
    <div v-else-if="!q" class="r-empty">{{ R.noQuestion }}</div>
    <div v-else class="r-qa">
      <nav class="r-qnav" :aria-label="R.questions"><button v-for="(x, k) in qs" :key="x.id" type="button" class="r-qn" :aria-current="k === i" @click="go(k)">
        <span class="r-ic" :data-t="isSettled(x) ? 'ok' : x.high && !x.answer ? 'you' : undefined">{{ isSettled(x) ? "✓" : k + 1 }}</span><span class="t">{{ x.text }}{{ x.high ? "" : ` · ${R.commonN}` }}</span></button></nav>
      <div class="r-qmain">
        <div class="r-qtop"><span class="r-cap">{{ R.qOf(i + 1, qs.length) }}</span>
          <span class="r-row"><span class="r-pill" :data-t="q.high ? 'warn' : undefined">{{ q.high ? R.high : R.common }}</span>
            <button type="button" class="r-btn" data-sm :disabled="i === 0" :aria-label="R.prev" @click="go(i - 1)">←</button><button type="button" class="r-btn" data-sm :disabled="i === qs.length - 1" :aria-label="R.next" @click="go(i + 1)">→</button></span></div>
        <h3>{{ q.text }}</h3>
        <div class="r-ctx"><h4>{{ R.tickets }}</h4>
          <template v-for="t in q.tickets" :key="t.n"><NuxtLink v-if="cardLink(t.n)" :to="`/releases/${release.id}/build`" class="r-link" style="display: flex; gap: 8px; padding: 5px 10px; font-size: 13px; text-decoration: none; color: inherit"><span class="r-mono r-cap">#{{ t.n }}</span><span>{{ t.title }}</span></NuxtLink>
            <div v-else style="display: flex; gap: 8px; padding: 5px 10px; font-size: 13px"><span class="r-mono r-cap">#{{ t.n }}</span><span>{{ t.title }}</span></div></template>
          <p>{{ q.why }}</p></div>
        <div v-if="!isLive && q.rec && q.answer !== q.rec.label" class="r-sug"><div><b>{{ R.suggestion(q.rec.by, q.rec.label) }}</b><small>{{ q.rec.why }}</small></div><button v-if="!isLive" type="button" class="r-btn" data-k="main" @click="pick(q.rec.label, true)">{{ R.adopt }}</button></div>
        <div v-if="!isLive" class="r-choices" role="radiogroup" :aria-label="R.answer">
          <button v-for="(o, k) in q.options" :key="o.label" type="button" class="r-ch" role="radio" :aria-checked="q.answer === o.label" :disabled="ro" @click="pick(o.label)"><kbd>{{ k + 1 }}</kbd><span><b>{{ o.label }}</b> <span v-if="o.proposed" class="r-pill" data-t="info">{{ R.proposed }}</span><small>{{ o.effect }}</small></span></button>
          <button type="button" class="r-ch" data-later role="radio" :aria-checked="q.answer === LATER" :disabled="ro" @click="pick(LATER)"><kbd>{{ q.options.length + 1 }}</kbd><span><b>{{ R.later }}</b><small>{{ q.high ? R.laterHigh : R.laterCommon }}</small></span></button>
        </div>
        <div v-else class="r-live">
          <p v-if="q.answerKey" class="r-cap">{{ L2.answered(keyLabel(q)) }}</p>
          <div class="r-choices" role="radiogroup" :aria-label="R.answer">
            <button v-for="(o, k) in q.options" :key="o.key ?? o.label" type="button" class="r-ch" role="radio" :aria-checked="cur === o.key || (!cur && q.answerKey === o.key)" :disabled="!writable || !!busy" @click="o.key && choose(o.key)"><kbd>{{ o.key ?? k + 1 }}</kbd><span><b>{{ o.label }}</b> <span v-if="q.rec?.key && q.rec.key === o.key" class="r-pill" data-t="info">{{ L2.recommended }}</span><small>{{ o.effect }}</small></span></button>
          </div>
          <p v-if="q.rec" class="r-cap"><b>{{ q.options.length ? L2.why(q.rec.key ?? '') : L2.recommendedOnly }} :</b> {{ q.rec.why }}</p>
          <div class="r-row" role="group" :aria-label="R.answer">
            <button v-if="canAgree(q)" type="button" class="r-btn" :aria-pressed="cur === 'agree'" :disabled="!writable || !!busy" @click="choose('agree')">{{ L2.agree }}</button>
            <button type="button" class="r-btn" :aria-pressed="cur === 'other'" :disabled="!writable || !!busy" @click="choose('other')">{{ L2.other }}</button>
            <button type="button" class="r-btn" :aria-pressed="cur === 'no'" :disabled="!writable || !!busy" :title="L2.noTitle" @click="choose('no')">{{ L2.no }}</button>
            <button type="button" class="r-btn" :aria-pressed="cur === 'dig'" :disabled="!writable || !!busy" :title="L2.digTitle(q.rec?.by || 'Product')" @click="choose('dig')">{{ L2.dig }}</button>
            <button type="button" class="r-btn" :aria-pressed="cur === 'later'" :disabled="!writable || !!busy" @click="choose('later')">{{ L2.later }}</button>
            <button type="button" class="r-btn" :aria-pressed="cur === 'visual'" :disabled="!writable || !!busy" :title="L2.visualTitle" @click="choose('visual')">{{ L2.visual }}</button>
          </div>
          <form v-if="cur && writable" class="r-composer" @submit.prevent="submit">
            <label :for="`r-note-${q.id}`" class="sr-only">{{ L2.note }}</label>
            <textarea :id="`r-note-${q.id}`" v-model="notes[q.id]" :placeholder="L2.ph[cur] ?? L2.ph.note" :required="needsNote(cur)" rows="3" maxlength="3000" />
            <button type="submit" class="r-btn" data-k="main" data-sm :disabled="!!busy">{{ busy === q.id ? L2.sending : isVisual(cur) ? L2.sendVisual : L2.send }}</button>
            <button type="button" class="r-btn" data-sm :disabled="!!busy" @click="cancel">{{ L2.cancel }}</button>
          </form>
          <p v-if="fb && fb.qid === q.id" class="r-cap" :data-t="fb.ok ? 'ok' : 'bad'" role="status" aria-live="polite">{{ fb.text }}</p>
        </div>
        <div class="r-thread"><h4><span>{{ R.discuss }}</span><span>{{ R.messages(q.thread.length) }}</span></h4>
          <div ref="msgs" class="r-msgs" aria-live="polite"><span v-if="!q.thread.length" class="r-cap">{{ R.empty }}</span>
            <div v-for="(m, k) in q.thread" :key="k" class="r-msg" :data-me="m.me || undefined"><span class="by">{{ m.me ? R.me : R.agent }}</span>{{ m.text }}
              <div v-if="m.option && !q.options.some((o) => o.label === m.option!.label)" style="margin-top: 5px"><button type="button" class="r-btn" data-sm @click="adoptOption(q, m.option!)">{{ R.addOption(m.option.label) }}</button></div></div></div>
          <div v-if="!isLive" class="r-row" style="padding: 0 10px 8px"><button v-for="p in R.quick" :key="p" type="button" class="r-btn" data-sm @click="send(p)">{{ p }}</button></div>
          <form v-if="!isLive" class="r-composer" @submit.prevent="send(msg)"><label for="r-msg" class="sr-only">{{ R.message }}</label><input id="r-msg" v-model="msg" :placeholder="R.write" autocomplete="off"><button type="submit" class="r-btn" data-k="main" data-sm>{{ R.send }}</button></form></div>
        <div v-if="canTalk" class="r-thread"><h4><span>{{ L2.conversation }}</span><span>{{ R.messages(talk.length) }}</span></h4>
          <div class="r-msgs" aria-live="polite"><span v-if="!talk.length" class="r-cap">{{ L2.noMessages }}</span>
            <div v-for="(m, k) in talk" :key="k" class="r-msg" :data-me="m.me || undefined"><span class="by">{{ m.by }}</span>{{ m.text }}</div></div>
          <form class="r-composer" @submit.prevent="sendTalk"><label for="r-talk" class="sr-only">{{ L2.messageLabel }}</label><textarea id="r-talk" v-model="live" :placeholder="L2.writeMessage" rows="2" maxlength="4000" :disabled="liveBusy" />
            <button type="submit" class="r-btn" data-k="main" data-sm :disabled="liveBusy">{{ liveBusy ? L2.sending : L2.sendMessage }}</button></form>
          <p v-if="liveFb" class="r-cap" :data-t="liveFb.ok ? 'ok' : 'bad'" role="status" aria-live="polite">{{ liveFb.text }}</p></div>
        <div class="r-qfoot"><span class="r-cap">{{ R.keysTouches }} 1–{{ q.options.length + 1 }} {{ R.keys }} ← → {{ R.keysNav }}</span>
          <button v-if="i < qs.length - 1" type="button" class="r-btn" :data-k="q.answer ? 'main' : undefined" @click="go(i + 1)">{{ q.answer ? R.following : R.skip }} →</button>
          <NuxtLink v-else-if="grillDone(s)" :to="`/releases/${release.id}/build`" class="r-btn" data-k="main" style="text-decoration: none">{{ R.toBuild }}</NuxtLink><span v-else class="r-cap">{{ R.remaining }}</span></div>
      </div>
    </div>
  </section>
</template>
