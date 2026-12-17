<script setup lang="ts">
// The conversation column of a card: the thread of its handler when there is one, read by the Session layer's region (it knows the handler's id and the mark of what the card
// saw move, `moved`: a message told, a reply written), else its empty state (no handler, or the thread still loading); in both, the questions the handler asked at the end
// (CardTalkAsk: waiting, or answered and not yet carried by a run: the thread's last run says which) and the field, which answers the ask it targets (`cardTalkTarget`: the last that waits, or the one chosen, none after ✕) or else tells the
// handler. On a narrow screen a badge « Question en attente ↓ » shows while no ask that waits is on screen and scrolls to the first.
// The deposits of the card stand in it where the domain placed them (`detail.marks`, `CardTalkMarks`): at its head (`lead`, also first in the empty state), before the answer of the run they were made in (`during`), under the answer (`beneath`).
// The delegations at work or waiting to be read end the thread, before the asks (`CardDelegationsRegion`, card 453; it reads them itself).
// A questionnaire ask draws its steps in its bubble; « Autre… » there aims the field at the question (`other`) and the field's send writes that
// question's draft, nothing leaves. Presenter: it reads nothing but the thread, by the region, and writes nothing; the page holds the drafts and the acts (`tell`, `reply`, `answer`).
import type { CardTalkAsk as Ask } from "../../utils/cardTalk";
import type { CardAnswerDraft, CardAnswerDrafts } from "../../utils/cardDrafts";
import type { CardAnswers, CardDetail, CardQuestion, CardReply } from "../../utils/cards";

const { t } = useI18n();
const { narrow } = useNav();
const props = defineProps<{ detail: CardDetail; now: number; telling: boolean; told: string; replying: boolean; replyFailure: string; answering?: boolean; answerFailure?: string }>();
const message = defineModel<string>("message", { default: "" });
const files = defineModel<File[]>("files", { default: () => [] });
const answerDrafts = defineModel<CardAnswerDrafts>("answerDrafts", { default: () => ({}) });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const emit = defineEmits<{ tell: []; reply: [r: CardReply]; answer: [a: CardAnswers] }>();

// What the field answers depends on the asks that wait alone, which no run changes; the tail draws the others as the thread's last run says (`asksAfter`).
const asks = computed(() => cardTalkAsks(props.detail, null));
const asksAfter = (last: { start?: string | null } | null) => cardTalkAsks(props.detail, last?.start ?? null);
// What the card saw move of its handler or of what was said to it: after a tell its `pending`, `status` or `runs`, after a reply the journal. The thread is read again then.
const moved = computed(() => `${props.detail.journal.length}|${props.detail.handler ? `${props.detail.handler.id}:${props.detail.handler.status}:${props.detail.handler.runs}:${props.detail.handler.pending}` : ""}`);
const waiting = computed(() => asks.value.filter((a) => a.state === "pending"));
const chosen = ref<number | null>(null);
const dismissed = ref(false);
const target = computed(() => cardTalkTarget(asks.value, chosen.value, dismissed.value));
// A new ask that waits is what the field answers again: the choice and the ✕ hold until then.
const signature = computed(() => waiting.value.map((a) => a.id).join());
watch(signature, () => { chosen.value = null; dismissed.value = false; });
// « Autre… » of a question of a questionnaire: the field answers it, until its text is written, ✕, or a new ask comes.
const other = ref<{ ask: number; question: CardQuestion } | null>(null);
watch(signature, () => { other.value = null; });
const keep = (ask: number, d: Record<string, CardAnswerDraft>) => { answerDrafts.value = { ...answerDrafts.value, [String(ask)]: d }; };
function note() {
  const o = other.value;
  if (!o || !message.value.trim()) return;
  keep(o.ask, { ...answerDrafts.value[String(o.ask)], [o.question.id]: { ...(answerDrafts.value[String(o.ask)]?.[o.question.id] ?? cardDraftFrom()), other: true, free: message.value.trim() } });
  message.value = "";
  other.value = null;
}
function send(artifact: number, answers: { question: string; option: string; note: string }[], closing: string, files: File[]) {
  emit("answer", { answers: answers.map((a) => ({ artifact, ...a })), ...(closing ? { closing } : {}), ...(files.length ? { files } : {}) });
}
const bubble = (a: Ask) => ({ ask: a, target: a.id === target.value?.id, now: props.now, busy: props.answering, failure: props.answerFailure, drafts: answerDrafts.value[String(a.id)] ?? {}, contexts: contexts.value });
const pick = (id: number) => { chosen.value = id; dismissed.value = false; };
const aim = (ask: number, question: CardQuestion) => { other.value = { ask, question }; };
const field = computed(() => ({ target: other.value ? null : target.value, other: other.value?.question.text ?? null, about: `card:${props.detail.card.id}`, busy: target.value && !other.value ? props.replying : props.telling, failure: target.value && !other.value ? props.replyFailure : props.told }));
const reply = (kind: string) => { if (target.value) emit("reply", { kind, to: target.value.id }); };

// The thread follows its tail: stuck to the bottom, an ask that comes or is answered stays in view.
const thread = ref<{ follow: () => void } | null>(null);
watch(() => asks.value.map((a) => `${a.id}:${a.state}`).join(), () => thread.value?.follow(), { flush: "post" });

// The badge: shown on a narrow screen while the asks that wait are all known to be out of the viewport (or of the thread's scroll).
const root = ref<HTMLElement>();
const onScreen = ref(new Map<number, boolean>());
const unseen = computed(() => waiting.value.length > 0 && waiting.value.every((a) => onScreen.value.get(a.id) === false));
let observer: IntersectionObserver | undefined;
function watchAsks() {
  observer?.disconnect();
  onScreen.value = new Map();
  if (!observer) return;
  for (const el of root.value?.querySelectorAll<HTMLElement>("[data-ask][data-state=pending]") ?? []) observer.observe(el);
}
onMounted(() => {
  if (typeof IntersectionObserver === "undefined") return;
  observer = new IntersectionObserver((entries) => {
    const next = new Map(onScreen.value);
    for (const e of entries) next.set(Number((e.target as HTMLElement).dataset.ask), e.isIntersecting);
    onScreen.value = next;
  });
  watchAsks();
});
watch(signature, () => nextTick(watchAsks));
onBeforeUnmount(() => observer?.disconnect());
const scrollToFirst = () => root.value?.querySelector("[data-ask][data-state=pending]")?.scrollIntoView({ behavior: "smooth", block: "center" });
</script>

<template>
  <div ref="root" class="card-talk-asks" data-test="card-talk-asks">
    <SessionConversationRegion ref="thread" class="card-talk-asks__region" :owner="`card:${detail.card.id}`" :session="detail.handler?.id ?? ''" :moved="moved" :composer="{ surface: 'card-handler', dataTest: 'card-talk' }">
      <template #empty="{ reading }">
        <BaseEmpty v-if="reading">{{ t("card.talk.reading") }}</BaseEmpty>
        <BaseEmpty v-else>{{ t("card.talk.noHandler") }}</BaseEmpty>
        <CardTalkMarks :marks="cardMarksAt(detail.marks, 'lead')" :card="detail.card" />
        <div v-if="asks.length" class="card-talk-asks__tail">
          <CardTalkAsk v-for="a in asksAfter(null)" :key="a.id" v-bind="bubble(a)" @update:drafts="(d) => keep(a.id, d)" @update:contexts="(c) => (contexts = c)" @pick="pick" @send="send" @other="aim" />
        </div>
      </template>
      <template #lead><CardTalkMarks :marks="cardMarksAt(detail.marks, 'lead')" :card="detail.card" /></template>
      <template #during="{ run }"><CardTalkMarks :marks="cardMarksAt(detail.marks, 'during', run)" :card="detail.card" /></template>
      <template #beneath="p"><CardTalkMarks :marks="'message' in p ? cardMarksAt(detail.marks, 'message', p.run, Number(p.message)) : cardMarksAt(detail.marks, 'reply', p.run)" :card="detail.card" /></template>
      <template #tail="{ last }">
        <CardDelegationsRegion :card="String(detail.card.id)" />
        <div v-if="asksAfter(last).length" class="card-talk-asks__tail">
          <CardTalkAsk v-for="a in asksAfter(last)" :key="a.id" v-bind="bubble(a)" @update:drafts="(d) => keep(a.id, d)" @update:contexts="(c) => (contexts = c)" @pick="pick" @send="send" @other="aim" />
        </div>
      </template>
      <template #field>
        <UButton v-if="narrow && unseen" class="card-talk-asks__badge" size="sm" color="primary" icon="i-lucide-arrow-down" trailing :label="t('card.asks.badge')" data-test="card-talk-badge" @click="scrollToFirst" />
        <CardTalkField v-model:message="message" v-model:files="files" v-bind="field" @tell="emit('tell')" @reply="reply" @note="note" @dismiss="other ? (other = null) : (dismissed = true)" />
      </template>
    </SessionConversationRegion>
  </div>
</template>
