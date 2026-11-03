<script setup lang="ts">
// Décisions du Directeur (lot F1) : les asks à trancher (réponse, « Pas assez clair »), par les commandes ask-answer et ask-brief ; rien n'est
// simulé. Les conversations avec le maestro et les départements sont dans la page Conversations.
import { ASK_CHOICES, type AskChoice } from "../../contract-guildery/releases";
import type { AskView } from "../../contract-guildery/mail";
import { answerCommand, askOptions, briefCommand, briefState } from "~/utils/mail";
useHead({ title: "Décisions · Debussy" });
const M = L.mail;
const mail = useMail();
usePoll(mail.refresh, 20_000);

type Pick = AskChoice | "unclear" | null;
const sel = reactive<Record<string, Pick>>({});
const drafts = reactive<Record<string, string>>({});
const errors = reactive<Record<string, string>>({});
const notice = ref("");
const asks = computed(() => mail.view.value?.asks.open ?? []);
const waiting = computed(() => asks.value.filter((a) => !a.reply));
const sent = computed(() => asks.value.filter((a) => a.reply));
const closed = computed(() => mail.view.value?.asks.closed ?? []);
const say = { noteRequired: M.noteRequired, tooLong: M.noteTooLong };
const when = (iso: string) => new Date(iso).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const pickOf = (a: AskView, k: Pick) => { sel[a.key] = sel[a.key] === k ? null : k; errors[a.key] = ""; };
const noteHolder = (a: AskView) => (sel[a.key] === "other" ? M.placeholderOther : sel[a.key] === "unclear" ? M.placeholderUnclear : M.placeholderNote);
const stateText = (a: AskView) => {
  const s = briefState(a);
  return s.kind === "redo" ? M.state.redo : s.kind === "unread" ? M.state.unread : s.kind === "bounced" ? M.state.bounced : M.state.read(s.seconds);
};
async function submitAsk(a: AskView) {
  const choice = sel[a.key];
  if (!choice) return;
  const note = drafts[a.key] ?? "";
  const b = choice === "unclear" ? briefCommand(a.key, note, say) : answerCommand(a.key, choice, note, say);
  if (!b.ok) { errors[a.key] = b.error; return; }
  // Optimiste : la décision passe à « envoyée » au geste ; refusée, elle revient avec sa sélection, sa note et le refus dit.
  sel[a.key] = null; drafts[a.key] = ""; errors[a.key] = "";
  notice.value = choice === "unclear" ? M.briefSent : M.answerSent;
  const r = await mail.send(b.command);
  if (!r.ok) { sel[a.key] = choice; drafts[a.key] = note; errors[a.key] = `${M.failed} · ${mail.said(r)}`; notice.value = ""; }
}

const askable = computed(() => mail.can("ask-answer"));
const briefable = computed(() => mail.can("ask-brief"));
const optionsOf = (a: AskView) => askOptions(a);
const isChoice = (k: string): k is AskChoice => (ASK_CHOICES as readonly string[]).includes(k);
</script>

<template>
  <ComingSoon v-if="!mail.available.value" :title="M.title" :text="M.unavailableText" />
  <div v-else class="mail">
    <header class="top">
      <h1>{{ M.title }}</h1>
    </header>
    <p v-if="mail.error.value" class="err" role="alert">{{ M.loadFailed }} · {{ mail.error.value }}</p>
    <p v-if="notice" class="ok" role="status">{{ notice }} <button type="button" class="link" @click="notice = ''">×</button></p>

    <section class="asks" :aria-label="M.title">
      <p class="intro">{{ M.intro }}</p>
      <h2>{{ M.open(waiting.length) }}</h2>
      <p v-if="!waiting.length" class="empty">{{ M.nothingWaiting }}</p>
      <article v-for="a in waiting" :key="a.key" class="ask" :aria-label="a.brief?.title || a.question">
        <div class="meta">{{ a.date }} <span class="chip" :data-warn="briefState(a).kind === 'bounced' || undefined" :title="a.brief?.readerNote || a.brief?.missing || undefined">{{ stateText(a) }}</span></div>
        <h3>{{ a.brief?.title || a.question || a.raw }}</h3>
        <template v-if="a.brief">
          <p v-if="a.brief.question && a.brief.question !== a.brief.title" class="qq">{{ a.brief.question }}</p>
          <p v-if="a.brief.context" class="why">{{ a.brief.context }}</p>
          <p v-if="a.brief.whyNow" class="why"><b>{{ M.whyNow }}</b> {{ a.brief.whyNow }}</p>
          <ul v-if="a.brief.situation.length" class="sit"><li v-for="(x, i) in a.brief.situation" :key="i">{{ x }}</li></ul>
          <p v-if="a.brief.verdict === 'bounced' && a.brief.missing" class="why"><b>{{ M.missing }}</b> {{ a.brief.missing }}</p>
        </template>
        <p v-else-if="a.context" class="why">{{ a.context }}</p>
        <div class="opts">
          <button v-for="o in optionsOf(a)" :key="o.key" type="button" class="opt" :data-sel="sel[a.key] === o.key || undefined" :data-rec="a.brief?.recommendation?.key === o.key || undefined" :disabled="!askable || !isChoice(o.key)" @click="isChoice(o.key) && pickOf(a, o.key)">
            <b>{{ o.key }}</b><span>{{ a.brief?.options.find((x) => x.key === o.key)?.label || o.label }}<em v-if="a.brief?.recommendation?.key === o.key" class="rec">{{ M.recommended }}</em></span>
            <small v-if="a.brief?.options.find((x) => x.key === o.key)?.effect">{{ a.brief?.options.find((x) => x.key === o.key)?.effect }}</small>
          </button>
        </div>
        <p v-if="a.brief?.recommendation?.why" class="why">{{ M.readerRecommends }} {{ a.brief.recommendation.key }} : {{ a.brief.recommendation.why }}</p>
        <p v-if="a.brief?.links.length" class="links"><a v-for="l in a.brief.links" :key="l.url" :href="l.url" target="_blank" rel="noopener noreferrer">{{ l.label || l.url }}</a></p>
        <div class="opts small">
          <button type="button" class="opt" :data-sel="sel[a.key] === 'other' || undefined" :disabled="!askable" @click="pickOf(a, 'other')">{{ M.other }}</button>
          <button type="button" class="opt" :data-sel="sel[a.key] === 'later' || undefined" :disabled="!askable" @click="pickOf(a, 'later')">{{ M.later }}</button>
          <button v-if="a.brief && !a.redo" type="button" class="opt" :data-sel="sel[a.key] === 'unclear' || undefined" :disabled="!briefable" :title="M.unclearHint" @click="pickOf(a, 'unclear')">{{ M.unclear }}</button>
        </div>
        <form v-if="sel[a.key]" class="form" @submit.prevent="submitAsk(a)">
          <textarea v-model="drafts[a.key]" :placeholder="noteHolder(a)" :aria-label="noteHolder(a)" rows="3" />
          <div class="row"><button type="submit" class="go" :disabled="mail.busy.value">{{ mail.busy.value ? M.sending : sel[a.key] === 'unclear' ? M.redo : M.send }}</button><button type="button" class="link" @click="sel[a.key] = null">{{ M.cancel }}</button></div>
        </form>
        <p v-if="errors[a.key]" class="err" role="alert">{{ errors[a.key] }}</p>
        <details v-if="a.brief" class="raw"><summary>{{ M.rawAsk }}</summary><p>{{ a.raw }}</p></details>
      </article>

      <template v-if="sent.length">
        <h2>{{ M.answeredAsks }}</h2>
        <article v-for="a in sent" :key="a.key" class="ask sent" :aria-label="a.brief?.title || a.question">
          <div class="meta">{{ a.date }}</div>
          <h3>{{ a.brief?.title || a.question || a.raw }}</h3>
          <p class="why">{{ M.replySent(when(a.reply!.at), a.reply!.handled) }}</p>
        </article>
      </template>
      <details v-if="closed.length" class="closed"><summary>{{ M.closedAsks }}</summary><p v-for="a in closed" :key="a.key">{{ a.raw }}</p></details>
    </section>
  </div>
</template>

<style scoped>
.mail { padding: 20px 28px 40px; max-width: 1100px; }
.top { display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; margin-bottom: 12px; }
h1 { margin: 0; font: var(--sk-title-weight) 22px/1.1 var(--sk-font-display); }
h2 { margin: 22px 0 8px; font: 600 13px/1.2 var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink2); }
h3 { margin: 4px 0 6px; font: 600 16px/1.3 var(--sk-font-display); }
.intro, .empty, .why, .qq { font-size: 13.5px; line-height: 1.5; color: var(--sk-ink2); max-width: 70ch; margin: 6px 0; }
.ask { border: 1px solid var(--sk-line); border-radius: var(--sk-radius); padding: 14px 16px; margin: 10px 0; }
.ask.sent { opacity: .85; }
.meta { font-size: 12px; color: var(--sk-ink3); display: flex; gap: 8px; align-items: center; }
.chip { padding: 0 8px; border-radius: 99px; background: var(--sk-sunk); font-size: 11.5px; }
.chip[data-warn] { outline: 1px solid var(--sk-line2); }
.sit { margin: 6px 0; padding-left: 20px; font-size: 13.5px; color: var(--sk-ink2); }
.opts { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0; }
.opt { display: grid; grid-template-columns: auto 1fr; gap: 2px 10px; text-align: left; padding: 8px 12px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: transparent; color: inherit; cursor: pointer; font-size: 13.5px; max-width: 100%; }
.opt small { grid-column: 2; color: var(--sk-ink3); }
.opt[data-sel] { border-color: var(--sk-ink); background: var(--sk-sunk); }
.opt[data-rec] { border-color: var(--sk-line2); }
.opt:disabled { opacity: .5; cursor: not-allowed; }
.opts.small .opt { display: inline-block; }
.rec { margin-left: 8px; font-size: 11px; font-style: normal; color: var(--sk-ink3); }
.form { display: flex; flex-direction: column; gap: 8px; margin-top: 8px; }
textarea { width: 100%; padding: 8px 10px; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); background: transparent; color: inherit; font: inherit; resize: vertical; }
.row { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.go { padding: 6px 16px; border-radius: var(--sk-radius); border: 1px solid var(--sk-ink); background: var(--sk-ink); color: var(--sk-bg, #fff); cursor: pointer; font-size: 13px; }
.go:disabled { opacity: .5; cursor: wait; }
.link { background: none; border: 0; color: var(--sk-ink2); cursor: pointer; text-decoration: underline; font-size: 13px; }
.err { color: var(--sk-bad, #b3261e); font-size: 13px; margin: 6px 0; }
.ok { color: var(--sk-ink2); font-size: 13px; }
.links a { margin-right: 12px; font-size: 13px; }
.raw, .closed { margin-top: 10px; font-size: 13px; color: var(--sk-ink2); }
@media (max-width: 900px) { .mail { padding: 16px; } }
</style>
