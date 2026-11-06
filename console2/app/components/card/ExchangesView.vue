<script setup lang="ts">
// Le présentateur de l'onglet Échanges (groupe Échanges, `card-exchanges`) : le fil du journal d'une carte orchestrée, dans l'ordre. L'orchestrateur à gauche,
// le Director à droite, le moteur au centre en petit. Ce qui attend le Director (question ouverte, demande de validation, cadrage à trancher) est marqué « à toi » ;
// ce qui est passé reste lisible, sans le bruit. La note d'un superviseur de carte (SUP-6) est un aparté, en retrait et sans geste ; un bouton les masque ou les montre (OQ-14).
// Il lit un `vm` (utils/exchangesView) et émet les gestes ; leur envoi (réponse, verdict, message) est dans composables/useExchangesOrchestrator.
import type { ExchangeAskView } from "@contract";
import type { ExchangeRow } from "~/utils/exchanges";
import { rowLabel, rowText, rowWhen, visibleRows, type ExchangesVM } from "~/utils/exchangesView";

const props = defineProps<{ vm: ExchangesVM }>();
const emit = defineEmits<{ pick: [ExchangeAskView, ExchangeRow, { id: string; label: string }]; validate: []; refuse: []; sendReply: [] }>();
const reply = defineModel<string>("reply", { required: true });
const refusing = defineModel<string | null>("refusing", { required: true });
const refuseNote = defineModel<string>("refuseNote", { required: true });
const E = L.card.exchanges;
const showNotes = ref(true);
const shown = computed(() => visibleRows(props.vm.rows, showNotes.value));
</script>

<template>
  <div class="pane">
    <p class="intro">{{ E.intro }}</p>
    <p v-if="vm.x" class="state" role="status">
      <span class="chip">{{ E.phase }} : {{ vm.x.phase ?? E.noPhase }}</span>
      <span v-if="vm.awaiting" class="chip you">{{ E.awaiting }}</span>
      <span v-if="vm.x.ready" class="chip ok">{{ E.ready }}</span>
      <span v-if="vm.x.blocked" class="chip bad">{{ E.blocked }} : {{ vm.x.blocked }}</span>
    </p>
    <p v-if="!vm.rows.length" class="muted">{{ E.none }}</p>
    <button v-if="vm.notes" type="button" class="notes" data-act="notes" :aria-pressed="showNotes" @click="showNotes = !showNotes">
      {{ showNotes ? E.hideNotes : E.showNotes(vm.notes) }}
    </button>
    <ol class="log" role="log" aria-live="polite">
      <li v-for="r in shown" :key="r.id" class="row" :data-side="r.side" :data-awaiting="r.awaiting || undefined" :data-kind="r.kind">
        <div class="bubble">
          <header class="meta">
            <span class="who">{{ E.from[r.from] }}</span>
            <span class="what">{{ rowLabel(r) }}</span>
            <span v-if="r.by" class="by">{{ E.signedBy(r.by) }}</span>
            <span v-if="r.awaiting" class="chip you">{{ E.awaiting }}</span>
            <time class="at" :datetime="r.at">{{ rowWhen(r.at) }}</time>
          </header>
          <p v-if="r.title" class="title">{{ r.title }}</p>
          <p v-if="rowText(r)" class="text">{{ rowText(r) }}</p>
          <p v-if="r.about" class="about">{{ r.about.text }}</p>
          <ul v-if="r.asks.length" class="asks">
            <li v-for="a in r.asks" :key="a.id" class="ask" :data-open="(a.status === 'open' && !r.closed.includes(a.id)) || undefined">
              <p class="q">{{ a.text }} <span v-if="a.status === 'answered'" class="chip">{{ E.answered }}</span><span v-else-if="r.closed.includes(a.id)" class="chip">{{ E.closedAsk }}</span></p>
              <p v-if="a.context" class="ctx">{{ a.context }}</p>
              <ul class="opts">
                <li v-for="o in a.options" :key="o.id">
                  <button
                    v-if="!a.validate" type="button" class="opt" :disabled="!vm.canPick(a, r)" :data-picked="a.answer?.optionId === o.id || undefined"
                    :data-reco="a.recommendation?.optionId === o.id || undefined" :data-ask="a.id" :data-option="o.id" @click="emit('pick', a, r, o)"
                  >
                    {{ o.label }}<span v-if="a.recommendation?.optionId === o.id" class="reco">{{ E.recommended }}</span>
                  </button>
                </li>
              </ul>
              <div v-if="a.validate && a.status === 'open'" class="validate" data-validate>
                <p v-if="a.options.length" class="ctx">{{ a.options.map((o) => o.label).join(" · ") }}</p>
                <div class="vbtns">
                  <button type="button" class="opt vok" data-act="validate" :disabled="!vm.canVerdict" :title="E.validateHint" @click="emit('validate')">{{ E.validateBtn }}</button>
                  <button type="button" class="opt vno" data-act="refuse" :disabled="!vm.canVerdict" :aria-expanded="refusing === a.id" @click="refusing = refusing === a.id ? null : a.id">{{ E.refuse }}</button>
                </div>
                <form v-if="refusing === a.id" class="refuse" @submit.prevent="emit('refuse')">
                  <label :for="`refuse-${a.id}`" class="rl">{{ E.refuseNote }}</label>
                  <textarea :id="`refuse-${a.id}`" v-model="refuseNote" rows="2" maxlength="2000" />
                  <div class="vbtns">
                    <button type="submit" class="opt vno" data-act="refuse-confirm" :disabled="!vm.canVerdict || !refuseNote.trim()">{{ E.refuseConfirm }}</button>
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
    <form class="reply" @submit.prevent="emit('sendReply')">
      <label for="exchanges-reply" class="rl">{{ E.replyLabel }}</label>
      <textarea id="exchanges-reply" v-model="reply" rows="3" maxlength="2000" :disabled="!vm.canReply" :placeholder="vm.closed ? E.replyClosed : vm.canReply ? (vm.design ? E.replyDesignHint : E.replyHint) : E.replyOff" @keydown.meta.enter.prevent="emit('sendReply')" @keydown.ctrl.enter.prevent="emit('sendReply')" />
      <p v-if="vm.design" class="rl">{{ E.toDesign(vm.design.text) }} <NuxtLink :to="{ query: { ...$route.query, vue: 'conception' } }">{{ E.openDesign }}</NuxtLink></p>
      <button type="submit" class="send" :disabled="!vm.canReply || !reply.trim() || vm.replySending">{{ E.send }}</button>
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
.rl { font-size: 12.5px; font-weight: 600; color: var(--sk-ink2); }
.reply textarea { width: 100%; padding: 8px 10px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-sunk); color: var(--sk-ink); font: inherit; font-size: 13px; resize: vertical; }
.reply textarea:disabled, .send:disabled { opacity: .6; cursor: not-allowed; }
.send { align-self: flex-end; padding: 6px 14px; min-height: 36px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: none; color: var(--sk-ink); font: inherit; font-size: 13px; }
@media (max-width: 640px) { .bubble { max-width: 100%; } .row[data-side="right"] .bubble, .row[data-side="left"] .bubble { width: 100%; } .row[data-side="aside"] { padding-left: 12px; } .row[data-side="aside"] .bubble { width: 100%; } }
</style>
