<script setup lang="ts">
// L'onglet Échanges (groupe Échanges, `card-exchanges`) : le fil du journal d'une carte orchestrée, dans l'ordre. L'orchestrateur à gauche, le Director
// à droite, le moteur au centre en petit. Ce qui attend le Director (question ouverte, demande de validation, cadrage à trancher) est marqué « à toi » ;
// ce qui est passé reste lisible, sans le bruit. Les gestes : une option d'une question ouverte (commande `answer`, cadrage ou question posée en
// construction), Valider / Refuser sur une demande de validation (le verdict de la barre du bas), un message libre (`message`). Tous s'écrivent dans
// le journal de la carte ; l'orchestrateur les lit à sa prochaine reprise. Les verdicts Go / Ajuster / Rejeter restent ceux de la barre du bas.
// La note d'un superviseur de carte (SUP-6) est un aparté, en retrait et sans geste ; un bouton les masque ou les montre (OQ-14).
import type { ExchangeAskView } from "@contract";
import { awaitsYou, designOf, replyTarget, type ExchangeRow } from "~/utils/exchanges";
import type { Card, CardDetail } from "~/data/types";

const props = defineProps<{ card: Card; detail: CardDetail; rows: ExchangeRow[] }>();
const { gw, verdict } = useConsole();
const { answer, sendMessage, can, isSending, closed } = useCardDetail(props.card.task);
const toast = useToast();
const x = computed(() => props.detail.core?.exchanges);
const E = L.card.exchanges;
// « à toi » : l'attente de la carte, moins celle de la seule conception (son onglet a son propre point).
const awaiting = computed(() => awaitsYou(x.value, props.rows));
const notes = computed(() => props.rows.filter((r) => r.side === "aside").length);
const showNotes = ref(true);
const shown = computed(() => (showNotes.value ? props.rows : props.rows.filter((r) => r.side !== "aside")));
const when = (iso: string) => new Date(iso).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const label = (r: ExchangeRow): string => {
  switch (r.kind) {
    case "say": return E.say[r.say ?? "update"] ?? E.say.update!;
    case "armed": return E.armed;
    case "frame": return E.framed;
    case "ask": return r.asks[0]?.validate ? E.validate : E.ask;
    case "answer": return E.answerOf;
    case "phase": return E.phase;
    case "proof": return r.proof?.note ? E.note : E.proof;
    case "build": return E.build;
    case "ready": return E.ready;
    case "blocked": return E.blocked;
    case "note": return [E.noteOf, E.noteTopic[r.topic ?? ""]].filter(Boolean).join(" · ");
  }
};
const verdictWord = (v?: string) => ({ go: "Go", reframe: "Ajuster", close: "Rejeter", later: "Pas maintenant", validate: "Valider", refuse: "Refuser" } as Record<string, string>)[v ?? ""];
const sentToast = (description?: string) => toast.add({ title: E.sent, description: description ? `${description} · ${E.sentWhy}` : E.sentWhy, color: "success", icon: "i-lucide-send", duration: 5000 });
const failToast = (message: string) => toast.add({ title: E.notSent, description: message, color: "error", icon: "i-lucide-circle-alert" });
// Une option d'une question ouverte (hors demande de validation) : la commande `answer`.
const canPick = (a: ExchangeAskView, r: ExchangeRow) => a.status === "open" && !r.closed.includes(a.id) && !a.validate && can.value.answer && !isSending(`answer:${a.id}`);
async function pick(a: ExchangeAskView, row: ExchangeRow, o: { id: string; label: string }) {
  if (!canPick(a, row)) return;
  const r = await answer(a.id, { optionId: o.id });
  if (!r.ok) failToast(r.message);
  else sentToast(o.label);
}
// Une demande de validation : Valider est le verdict `validate` de la barre du bas ; Refuser est `adjust`, qui demande sa note.
const sending = computed(() => gw.sending(props.card.task));
const canVerdict = computed(() => gw.can("verdict") && !sending.value);
const refusing = ref<string | null>(null);
const refuseNote = ref("");
async function validate() {
  if (!canVerdict.value) return;
  const r = await verdict(props.card.task, "validate");
  if (!r.ok) toast.add({ title: E.notSent, description: r.error.message, color: "error", icon: "i-lucide-circle-alert" });
  else toast.add({ title: E.validated, description: E.sentWhy, color: "success", icon: "i-lucide-check", duration: 5000 });
}
async function refuse() {
  const note = refuseNote.value.trim();
  if (!canVerdict.value || !note) return;
  const r = await verdict(props.card.task, "adjust", note);
  if (!r.ok) { toast.add({ title: E.notSent, description: r.error.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
  refusing.value = null;
  refuseNote.value = "";
  toast.add({ title: E.refused, description: E.sentWhy, color: "success", icon: "i-lucide-check", duration: 5000 });
}
// Le message libre : la commande `message`, une ligne de texte seul du journal.
// Une question de conception ouverte reçoit ce texte (commande `answer`, qui la ferme) : envoyé en message, elle resterait ouverte.
const route = useRoute();
const reply = ref("");
const target = computed(() => replyTarget(x.value));
const designQuestion = computed(() => designOf(x.value).open?.text);
const replySending = computed(() => isSending(target.value ? `answer:${target.value}` : "message"));
const canReply = computed(() => (target.value ? can.value.answer : can.value.message) && !closed.value);
async function sendReply() {
  const t = reply.value.trim();
  if (!t || !canReply.value || replySending.value) return;
  const r = target.value ? await answer(target.value, { text: t }) : await sendMessage(t);
  if (!r.ok) { failToast(r.message); return; }
  reply.value = "";
  sentToast();
}
const textOf = (r: ExchangeRow): string => {
  if (r.kind !== "answer" || !r.answer) return r.text ?? "";
  return [verdictWord(r.answer.verdict), r.about?.label, r.answer.text].filter(Boolean).join(" · ");
};
</script>

<template>
  <div class="pane">
    <p class="intro">{{ E.intro }}</p>
    <p v-if="x" class="state" role="status">
      <span class="chip">{{ E.phase }} : {{ x.phase ?? E.noPhase }}</span>
      <span v-if="awaiting" class="chip you">{{ E.awaiting }}</span>
      <span v-if="x.ready" class="chip ok">{{ E.ready }}</span>
      <span v-if="x.blocked" class="chip bad">{{ E.blocked }} : {{ x.blocked }}</span>
    </p>
    <p v-if="!rows.length" class="muted">{{ E.none }}</p>
    <button v-if="notes" type="button" class="notes" data-act="notes" :aria-pressed="showNotes" @click="showNotes = !showNotes">
      {{ showNotes ? E.hideNotes : E.showNotes(notes) }}
    </button>
    <ol class="log" role="log" aria-live="polite">
      <li v-for="r in shown" :key="r.id" class="row" :data-side="r.side" :data-awaiting="r.awaiting || undefined" :data-kind="r.kind">
        <div class="bubble">
          <header class="meta">
            <span class="who">{{ E.from[r.from] }}</span>
            <span class="what">{{ label(r) }}</span>
            <span v-if="r.by" class="by">{{ E.signedBy(r.by) }}</span>
            <span v-if="r.awaiting" class="chip you">{{ E.awaiting }}</span>
            <time class="at" :datetime="r.at">{{ when(r.at) }}</time>
          </header>
          <p v-if="r.title" class="title">{{ r.title }}</p>
          <p v-if="textOf(r)" class="text">{{ textOf(r) }}</p>
          <p v-if="r.about" class="about">{{ r.about.text }}</p>
          <ul v-if="r.asks.length" class="asks">
            <li v-for="a in r.asks" :key="a.id" class="ask" :data-open="(a.status === 'open' && !r.closed.includes(a.id)) || undefined">
              <p class="q">{{ a.text }} <span v-if="a.status === 'answered'" class="chip">{{ E.answered }}</span><span v-else-if="r.closed.includes(a.id)" class="chip">{{ E.closedAsk }}</span></p>
              <p v-if="a.context" class="ctx">{{ a.context }}</p>
              <ul class="opts">
                <li v-for="o in a.options" :key="o.id">
                  <button
                    v-if="!a.validate" type="button" class="opt" :disabled="!canPick(a, r)" :data-picked="a.answer?.optionId === o.id || undefined"
                    :data-reco="a.recommendation?.optionId === o.id || undefined" :data-ask="a.id" :data-option="o.id" @click="pick(a, r, o)"
                  >
                    {{ o.label }}<span v-if="a.recommendation?.optionId === o.id" class="reco">{{ E.recommended }}</span>
                  </button>
                </li>
              </ul>
              <div v-if="a.validate && a.status === 'open'" class="validate" data-validate>
                <p v-if="a.options.length" class="ctx">{{ a.options.map((o) => o.label).join(" · ") }}</p>
                <div class="vbtns">
                  <button type="button" class="opt vok" data-act="validate" :disabled="!canVerdict" :title="E.validateHint" @click="validate">{{ E.validateBtn }}</button>
                  <button type="button" class="opt vno" data-act="refuse" :disabled="!canVerdict" :aria-expanded="refusing === a.id" @click="refusing = refusing === a.id ? null : a.id">{{ E.refuse }}</button>
                </div>
                <form v-if="refusing === a.id" class="refuse" @submit.prevent="refuse">
                  <label :for="`refuse-${a.id}`" class="rl">{{ E.refuseNote }}</label>
                  <textarea :id="`refuse-${a.id}`" v-model="refuseNote" rows="2" maxlength="2000" />
                  <div class="vbtns">
                    <button type="submit" class="opt vno" data-act="refuse-confirm" :disabled="!canVerdict || !refuseNote.trim()">{{ E.refuseConfirm }}</button>
                    <button type="button" class="opt" @click="refusing = null">{{ E.cancel }}</button>
                  </div>
                </form>
              </div>
              <p v-if="a.recommendation" class="why">{{ a.recommendation.why }}</p>
            </li>
          </ul>
          <div v-if="r.proof" class="proof">
            <CardProofImage v-if="r.proof.kind === 'image'" :src="r.proof.src" :alt="E.alt(r.proof.name)" :ratio="16 / 10" />
            <video v-else-if="r.proof.kind === 'video'" :src="r.proof.src" controls preload="metadata" class="video" />
            <span class="fname">{{ r.proof.name }}</span>
            <p v-if="r.proof.caption" class="cap">{{ r.proof.caption }}</p>
            <a class="raw" :href="r.proof.src" target="_blank" rel="noopener">{{ E.openProof }}</a>
          </div>
        </div>
      </li>
    </ol>
    <form class="reply" @submit.prevent="sendReply">
      <label for="exchanges-reply" class="rl">{{ E.replyLabel }}</label>
      <p v-if="target" class="to-design" data-reply-design>
        {{ E.replyToDesign(designQuestion ?? "") }}
        <NuxtLink :to="{ query: { ...route.query, vue: 'conception' } }">{{ E.toDesign }}</NuxtLink>
      </p>
      <textarea id="exchanges-reply" v-model="reply" rows="3" maxlength="2000" :disabled="!canReply" :placeholder="closed ? E.replyClosed : canReply ? (target ? E.replyDesignHint : E.replyHint) : E.replyOff" @keydown.meta.enter.prevent="sendReply" @keydown.ctrl.enter.prevent="sendReply" />
      <button type="submit" class="send" :disabled="!canReply || !reply.trim() || replySending">{{ E.send }}</button>
    </form>
  </div>
</template>

<style scoped>
.pane { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.intro, .muted { margin: 0; font-size: 13.5px; color: var(--sk-ink2); }
.state { margin: 0; display: flex; flex-wrap: wrap; gap: 6px; }
.chip { font-size: 11.5px; padding: 1px 8px; border-radius: 999px; background: var(--sk-sunk); color: var(--sk-ink2); overflow-wrap: anywhere; }
.chip.you { background: var(--sk-human-bg); color: var(--sk-human); font-weight: 600; }
.chip.ok { background: var(--st-delivered); color: var(--sk-ink); }
.chip.bad { background: var(--st-rejected); color: var(--sk-ink); }
.log { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.row { display: flex; min-width: 0; }
.row[data-side="left"] { justify-content: flex-start; }
.row[data-side="right"] { justify-content: flex-end; }
.row[data-side="center"] { justify-content: center; }
.bubble { max-width: min(100%, 640px); min-width: 0; padding: 8px 12px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-surface, transparent); display: flex; flex-direction: column; gap: 6px; }
.row[data-side="right"] .bubble { background: var(--sk-human-bg); border-color: transparent; }
.row[data-side="center"] .bubble { max-width: 100%; padding: 2px 10px; border-style: dashed; background: none; font-size: 12.5px; }
.row[data-side="aside"] { justify-content: flex-start; padding-left: 24px; }
.row[data-side="aside"] .bubble { background: none; border: 1px dotted var(--sk-ink3); border-left: 3px solid var(--sk-ink3); color: var(--sk-ink2); }
.row[data-side="aside"] .text { color: var(--sk-ink2); font-size: 13px; }
.by { font-family: var(--sk-font-mono); font-size: 11.5px; color: var(--sk-ink3); }
.notes { align-self: flex-start; padding: 4px 10px; min-height: 32px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: none; color: var(--sk-ink2); font: inherit; font-size: 12.5px; cursor: pointer; }
.notes:hover { background: var(--sk-sunk); }
.row[data-awaiting] .bubble { border: 2px solid var(--sk-human); }
.row:not([data-awaiting])[data-side="left"] .bubble { background: var(--sk-sunk); border-color: transparent; }
.meta { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 8px; font-size: 12px; color: var(--sk-ink3); }
.who { font-weight: 600; color: var(--sk-ink2); }
.what { color: var(--sk-ink2); }
.at { margin-left: auto; white-space: nowrap; }
.title { margin: 0; font-weight: 600; font-size: 14px; color: var(--sk-ink); overflow-wrap: anywhere; }
.text { margin: 0; font-size: 13.5px; line-height: 1.5; color: var(--sk-ink); white-space: pre-wrap; overflow-wrap: anywhere; }
.about { margin: 0; font-size: 12.5px; color: var(--sk-ink3); overflow-wrap: anywhere; }
.asks, .opts { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.ask { display: flex; flex-direction: column; gap: 4px; padding-left: 8px; border-left: 3px solid var(--sk-line); }
.ask[data-open] { border-left-color: var(--sk-human); }
.q { margin: 0; font-size: 13.5px; font-weight: 600; color: var(--sk-ink); overflow-wrap: anywhere; }
.ctx, .why { margin: 0; font-size: 12.5px; color: var(--sk-ink2); overflow-wrap: anywhere; }
.opts { flex-direction: row; flex-wrap: wrap; gap: 6px; }
.opt { display: inline-flex; align-items: baseline; gap: 6px; padding: 6px 10px; min-height: 36px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: none; color: var(--sk-ink); font: inherit; font-size: 13px; text-align: left; }
.opt:disabled { opacity: .75; cursor: not-allowed; }
.validate { display: flex; flex-direction: column; gap: 6px; }
.vbtns { display: flex; flex-wrap: wrap; gap: 6px; }
.vok { background: var(--sk-accent); color: var(--sk-ground); border-color: var(--sk-accent); font-weight: 600; }
.vok:disabled { color: var(--sk-ground); }
.refuse { display: flex; flex-direction: column; gap: 6px; }
.refuse textarea { width: 100%; padding: 8px 10px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-sunk); color: var(--sk-ink); font: inherit; font-size: 13px; resize: vertical; }
.opt:not(:disabled) { cursor: pointer; }
.opt:not(:disabled):hover { background: var(--sk-sunk); }
.opt[data-reco] { border-color: var(--sk-accent); }
.opt[data-picked] { background: var(--sk-sunk); border-color: var(--sk-ink3); font-weight: 600; opacity: 1; }
.reco { font-size: 11px; color: var(--sk-accent); }
.proof { display: flex; flex-direction: column; gap: 4px; align-items: flex-start; max-width: 100%; }
.proof :deep(img), .video { max-width: 100%; border-radius: var(--sk-radius); }
.video { width: 100%; max-width: 560px; background: #000; }
.fname { font-family: var(--sk-font-mono); font-size: 12px; color: var(--sk-ink3); overflow-wrap: anywhere; }
.cap { margin: 0; font-size: 12.5px; color: var(--sk-ink2); }
.raw { font-size: 12.5px; color: var(--sk-accent); }
.reply { display: flex; flex-direction: column; gap: 6px; border-top: 1px solid var(--sk-line); padding-top: 10px; }
.to-design { margin: 0; font-size: 12.5px; color: var(--sk-ink2); overflow-wrap: anywhere; }
.to-design a { color: var(--sk-accent); margin-left: 6px; }
.rl { font-size: 12.5px; font-weight: 600; color: var(--sk-ink2); }
.reply textarea { width: 100%; padding: 8px 10px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-sunk); color: var(--sk-ink); font: inherit; font-size: 13px; resize: vertical; }
.reply textarea:disabled, .send:disabled { opacity: .6; cursor: not-allowed; }
.send { align-self: flex-end; padding: 6px 14px; min-height: 36px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: none; color: var(--sk-ink); font: inherit; font-size: 13px; }
@media (max-width: 640px) { .bubble { max-width: 100%; } .row[data-side="right"] .bubble, .row[data-side="left"] .bubble { width: 100%; } .row[data-side="aside"] { padding-left: 12px; } .row[data-side="aside"] .bubble { width: 100%; } }
</style>
