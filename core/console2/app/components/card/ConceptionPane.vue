<script setup lang="ts">
import { useCardConversation } from "~/composables/card-detail/slices";
// L'onglet Conception (groupe Cadrage, `card-exchanges`) : la phase de conception optionnelle d'une carte orchestrée. Les écrans proposés (les mêmes que ceux
// du Prototype), la question ouverte avec ses options (commande `answer`, par option) et une réponse libre (`answer`, par texte) pour un mélange, puis
// l'historique des questions passées et de leurs réponses. Rien de tout cela n'est dans Échanges (rowsOf écarte la conception). La logique est dans
// `designOf` (utils/exchanges) ; ici, seulement l'affichage et les deux gestes.
import type { ExchangeAnswerView, ExchangeAskView } from "@contract";
import type { Card, CardDetail } from "~/data/types";
import type { ProtoScreen } from "~/composables/card-detail/load";
import { designOf } from "~/utils/exchanges";

const props = defineProps<{ card: Card; detail: CardDetail; screens: ProtoScreen[] }>();
const { answer, can, isSending, closed } = useCardConversation(props.card.task);
const toast = useToast();
const C = L.card.conception;
const E = L.card.exchanges;
const design = computed(() => designOf(props.detail.core?.exchanges));
const open = computed(() => design.value.open);
const past = computed(() => design.value.asks.filter((d) => d.ask.id !== open.value?.id));
const when = (iso: string) => new Date(iso).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const sentToast = (description?: string) => toast.add({ title: E.sent, description: description ? `${description} · ${E.sentWhy}` : E.sentWhy, color: "success", icon: "i-lucide-send", duration: 5000 });
const failToast = (message: string) => toast.add({ title: E.notSent, description: message, color: "error", icon: "i-lucide-circle-alert" });
const canAnswer = computed(() => !!open.value && can.value.answer && !closed.value && !isSending(`answer:${open.value.id}`));

async function pick(a: ExchangeAskView, o: { id: string; label: string }) {
  if (!canAnswer.value) return;
  const r = await answer(a.id, { optionId: o.id });
  if (!r.ok) failToast(r.message);
  else sentToast(o.label);
}
const free = ref("");
async function sendFree() {
  const a = open.value;
  const text = free.value.trim();
  if (!a || !text || !canAnswer.value) return;
  const r = await answer(a.id, { text });
  if (!r.ok) { failToast(r.message); return; }
  free.value = "";
  sentToast();
}
// Ce qu'une réponse dit : le libellé de l'option choisie, puis le texte libre.
const saidOf = (ask: ExchangeAskView, a: ExchangeAnswerView): string => [ask.options.find((o) => o.id === a.optionId)?.label, a.text].filter(Boolean).join(" · ");
</script>

<template>
  <div class="pane">
    <p class="intro">{{ C.intro }}</p>
    <p v-if="open" class="state" role="status"><span class="chip you">{{ E.awaiting }}</span></p>

    <section v-if="screens.length" class="block" :aria-label="C.screens">
      <CardPrototypePane :screens="screens" :intro="C.screensIntro" />
    </section>

    <section v-if="open" class="block ask" :aria-labelledby="`conc-q-${open.id}`" data-open>
      <h3 :id="`conc-q-${open.id}`" class="q">{{ open.text }}</h3>
      <p v-if="open.context" class="ctx">{{ open.context }}</p>
      <ul class="opts" :aria-label="C.optionsAria">
        <li v-for="o in open.options" :key="o.id">
          <button
            type="button" class="opt" :disabled="!canAnswer" :data-reco="open.recommendation?.optionId === o.id || undefined"
            :data-ask="open.id" :data-option="o.id" @click="pick(open, o)"
          >
            {{ o.label }}<span v-if="open.recommendation?.optionId === o.id" class="reco">{{ C.recommended }}</span>
          </button>
        </li>
      </ul>
      <p v-if="open.recommendation" class="ctx">{{ open.recommendation.why }}</p>
      <form class="free" @submit.prevent="sendFree">
        <label :for="`conc-free-${open.id}`" class="rl">{{ C.freeLabel }}</label>
        <textarea
          :id="`conc-free-${open.id}`" v-model="free" rows="3" maxlength="2000" :disabled="!canAnswer"
          :placeholder="closed ? C.freeClosed : can.answer ? C.freeHint : C.freeOff" @keydown.meta.enter.prevent="sendFree" @keydown.ctrl.enter.prevent="sendFree"
        />
        <button type="submit" class="send" :disabled="!canAnswer || !free.trim()">{{ C.send }}</button>
      </form>
    </section>
    <p v-else class="muted">{{ C.noOpen }}</p>

    <section v-if="past.length" class="block" :aria-label="C.history">
      <h3 class="h">{{ C.history }}</h3>
      <ol class="hist">
        <li v-for="d in past" :key="d.ask.id" class="past" :data-ask="d.ask.id">
          <p class="q">{{ d.ask.text }}</p>
          <p v-if="d.ask.context" class="ctx">{{ d.ask.context }}</p>
          <ul v-if="d.answers.length" class="said">
            <li v-for="(a, i) in d.answers" :key="i">
              <span class="who">{{ C.answerOf }}</span> {{ saidOf(d.ask, a) }} <time class="at" :datetime="a.at">{{ when(a.at) }}</time>
            </li>
          </ul>
          <p v-else class="muted">{{ C.noAnswer }}</p>
        </li>
      </ol>
    </section>
  </div>
</template>

<style scoped>
.pane { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
.intro, .muted { margin: 0; font-size: 13.5px; color: var(--sk-ink2); }
.state { margin: 0; display: flex; flex-wrap: wrap; gap: 6px; }
.chip { font-size: 11.5px; padding: 1px 8px; border-radius: 999px; background: var(--sk-sunk); color: var(--sk-ink2); }
.chip.you { background: var(--sk-human-bg); color: var(--sk-human); font-weight: 600; }
.block { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
.ask { padding: 10px 12px; border: 2px solid var(--sk-human); border-radius: var(--sk-radius); }
.q { margin: 0; font-size: 14px; font-weight: 600; color: var(--sk-ink); overflow-wrap: anywhere; }
.h { margin: 0; font-size: 13px; font-weight: 600; color: var(--sk-ink2); }
.ctx { margin: 0; font-size: 12.5px; color: var(--sk-ink2); overflow-wrap: anywhere; white-space: pre-wrap; }
.opts { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 6px; }
.opt { display: inline-flex; align-items: baseline; gap: 6px; padding: 6px 12px; min-height: 36px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: none; color: var(--sk-ink); font: inherit; font-size: 13px; text-align: left; }
.opt:disabled { opacity: .75; cursor: not-allowed; }
.opt:not(:disabled) { cursor: pointer; }
.opt:not(:disabled):hover { background: var(--sk-sunk); }
.opt:focus-visible, .send:focus-visible, .free textarea:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.opt[data-reco] { border-color: var(--sk-accent); }
.reco { font-size: 11px; color: var(--sk-accent); }
.free { display: flex; flex-direction: column; gap: 6px; border-top: 1px solid var(--sk-line); padding-top: 10px; }
.rl { font-size: 12.5px; font-weight: 600; color: var(--sk-ink2); }
.free textarea { width: 100%; padding: 8px 10px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-sunk); color: var(--sk-ink); font: inherit; font-size: 13px; resize: vertical; }
.free textarea:disabled, .send:disabled { opacity: .6; cursor: not-allowed; }
.send { align-self: flex-end; padding: 6px 14px; min-height: 36px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: none; color: var(--sk-ink); font: inherit; font-size: 13px; cursor: pointer; }
.hist { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.past { display: flex; flex-direction: column; gap: 4px; padding-left: 8px; border-left: 3px solid var(--sk-line); }
.past .q { font-size: 13.5px; }
.said { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 2px; font-size: 13px; color: var(--sk-ink); overflow-wrap: anywhere; }
.who { font-weight: 600; color: var(--sk-ink2); }
.at { margin-left: 6px; font-size: 12px; color: var(--sk-ink3); white-space: nowrap; }
@media (max-width: 640px) {
  .opt, .send { min-height: 44px; }
  .opts li { flex: 1 1 100%; }
  .opt { width: 100%; }
  .send { align-self: stretch; }
}
</style>
