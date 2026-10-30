<script setup lang="ts">
// Grill : une question à la fois, avec les tickets concernés, une suggestion, des réponses et une discussion.
import { LATER, grillHigh, grillDone, isSettled, type Release } from "~/utils/releases";
import { acceptSuggestions, adoptOption, answerQuestion } from "~/utils/releaseOps";
const props = defineProps<{ release: Release }>();
const R = L.releases.grill;
const rel = useReleases();
const s = computed(() => props.release.state);
const qs = computed(() => s.value.grill);
const i = computed(() => Math.min(s.value.grillAt, Math.max(0, qs.value.length - 1)));
const q = computed(() => qs.value[i.value]);
const open = computed(() => grillHigh(s.value).filter((x) => !isSettled(x)).length);
const ro = computed(() => !!props.release.live);   // lu au cœur : on lit les réponses, on n'en écrit pas ici
const msg = ref("");
const msgs = ref<HTMLElement | null>(null);
const go = (k: number) => { if (k >= 0 && k < qs.value.length) s.value.grillAt = k; };
const cardLink = (n: number) => s.value.cards.find((c) => c.issue === n);
const scroll = () => nextTick(() => { if (msgs.value) msgs.value.scrollTop = msgs.value.scrollHeight; });
const send = (t: string) => { const v = t.trim(); if (ro.value || !v || !q.value) return; rel.say(props.release, q.value.id, v, scroll); msg.value = ""; scroll(); };
const pick = (v: string, fromSuggestion = false) => { if (!ro.value && q.value) answerQuestion(q.value, v, fromSuggestion); };
function keys(e: KeyboardEvent) {
  const el = e.target as HTMLElement | null;
  if (!q.value || e.metaKey || e.ctrlKey || el?.tagName === "INPUT" || el?.tagName === "TEXTAREA") return;
  if (!ro.value && /^[1-9]$/.test(e.key)) { const k = +e.key - 1; if (k < q.value.options.length) pick(q.value.options[k]!.label, true); else if (k === q.value.options.length) pick(LATER, true); }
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
      <div class="r-row"><span class="r-pill" :data-t="open ? 'you' : 'ok'">{{ open ? R.toDecide(open) : R.passed }}</span><button v-if="!ro && qs.some((x) => !x.answer && x.rec)" type="button" class="r-btn" data-sm @click="acceptSuggestions(s)">{{ R.acceptAll }}</button></div></div>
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
        <div v-if="q.rec && q.answer !== q.rec.label" class="r-sug"><div><b>{{ R.suggestion(q.rec.by, q.rec.label) }}</b><small>{{ q.rec.why }}</small></div><button v-if="!ro" type="button" class="r-btn" data-k="main" @click="pick(q.rec.label, true)">{{ R.adopt }}</button></div>
        <div class="r-choices" role="radiogroup" :aria-label="R.answer">
          <button v-for="(o, k) in q.options" :key="o.label" type="button" class="r-ch" role="radio" :aria-checked="q.answer === o.label" :disabled="ro" @click="pick(o.label)"><kbd>{{ k + 1 }}</kbd><span><b>{{ o.label }}</b> <span v-if="o.proposed" class="r-pill" data-t="info">{{ R.proposed }}</span><small>{{ o.effect }}</small></span></button>
          <button type="button" class="r-ch" data-later role="radio" :aria-checked="q.answer === LATER" :disabled="ro" @click="pick(LATER)"><kbd>{{ q.options.length + 1 }}</kbd><span><b>{{ R.later }}</b><small>{{ q.high ? R.laterHigh : R.laterCommon }}</small></span></button>
        </div>
        <div class="r-thread"><h4><span>{{ R.discuss }}</span><span>{{ R.messages(q.thread.length) }}</span></h4>
          <div ref="msgs" class="r-msgs" aria-live="polite"><span v-if="!q.thread.length" class="r-cap">{{ R.empty }}</span>
            <div v-for="(m, k) in q.thread" :key="k" class="r-msg" :data-me="m.me || undefined"><span class="by">{{ m.me ? R.me : R.agent }}</span>{{ m.text }}
              <div v-if="m.option && !q.options.some((o) => o.label === m.option!.label)" style="margin-top: 5px"><button type="button" class="r-btn" data-sm @click="adoptOption(q, m.option!)">{{ R.addOption(m.option.label) }}</button></div></div></div>
          <div v-if="!ro" class="r-row" style="padding: 0 10px 8px"><button v-for="p in R.quick" :key="p" type="button" class="r-btn" data-sm @click="send(p)">{{ p }}</button></div>
          <form v-if="!ro" class="r-composer" @submit.prevent="send(msg)"><label for="r-msg" class="sr-only">{{ R.message }}</label><input id="r-msg" v-model="msg" :placeholder="R.write" autocomplete="off"><button type="submit" class="r-btn" data-k="main" data-sm>{{ R.send }}</button></form></div>
        <div class="r-qfoot"><span class="r-cap">{{ R.keysTouches }} 1–{{ q.options.length + 1 }} {{ R.keys }} ← → {{ R.keysNav }}</span>
          <button v-if="i < qs.length - 1" type="button" class="r-btn" :data-k="q.answer ? 'main' : undefined" @click="go(i + 1)">{{ q.answer ? R.following : R.skip }} →</button>
          <NuxtLink v-else-if="grillDone(s)" :to="`/releases/${release.id}/build`" class="r-btn" data-k="main" style="text-decoration: none">{{ R.toBuild }}</NuxtLink><span v-else class="r-cap">{{ R.remaining }}</span></div>
      </div>
    </div>
  </section>
</template>
