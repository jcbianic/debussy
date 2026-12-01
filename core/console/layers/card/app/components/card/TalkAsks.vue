<script setup lang="ts">
// The conversation column of a card: the thread of its handler when there is one (SessionChat), else its empty state (no handler, or the
// thread still loading); in both, the questions the handler asked at the end (CardTalkAsk: waiting, or answered and not yet carried by a run)
// and the field, which answers the ask it targets (`cardTalkTarget`: the last that waits, or the one chosen, none after ✕) or else tells the
// handler. On a narrow screen a badge « Question en attente ↓ » shows while no ask that waits is on screen and scrolls to the first.
// A questionnaire ask draws its steps in its bubble; « Autre… » there aims the field at the question (`other`) and the field's send writes that
// question's draft, nothing leaves. Presenter: it reads and writes nothing; the page holds the drafts, the reads and the acts (`tell`, `reply`, `answer`).
import type { CardTalkAsk as Ask } from "../../utils/cardTalk";
import type { CardAnswerDraft, CardAnswerDrafts } from "../../utils/cardDrafts";
import type { CardAnswers, CardDetail, CardQuestion, CardReply } from "../../utils/cards";

const { t } = useI18n();
const { narrow } = useNav();
const props = defineProps<{ detail: CardDetail; chat: Chat | null; now: number; telling: boolean; told: string; replying: boolean; replyFailure: string; answering?: boolean; answerFailure?: string }>();
const message = defineModel<string>("message", { default: "" });
const files = defineModel<File[]>("files", { default: () => [] });
const answerDrafts = defineModel<CardAnswerDrafts>("answerDrafts", { default: () => ({}) });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const emit = defineEmits<{ tell: []; reply: [r: CardReply]; answer: [a: CardAnswers] }>();

const asks = computed(() => cardTalkAsks(props.detail, props.chat?.last?.start ?? null));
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
const thread = ref<{ follow: () => void }>();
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
    <SessionChat v-if="detail.handler && chat" ref="thread" :chat="chat" :session="detail.handler.name" :now="now">
      <template #tail>
        <div v-if="asks.length" class="card-talk-asks__tail">
          <CardTalkAsk v-for="a in asks" :key="a.id" v-bind="bubble(a)" @update:drafts="(d) => keep(a.id, d)" @update:contexts="(c) => (contexts = c)" @pick="pick" @send="send" @other="aim" />
        </div>
      </template>
      <template #footer>
        <UButton v-if="narrow && unseen" class="card-talk-asks__badge" size="sm" color="primary" icon="i-lucide-arrow-down" trailing :label="t('card.asks.badge')" data-test="card-talk-badge" @click="scrollToFirst" />
        <CardTalkField v-model:message="message" v-model:files="files" v-bind="field" @tell="emit('tell')" @reply="reply" @note="note" @dismiss="other ? (other = null) : (dismissed = true)" />
      </template>
    </SessionChat>
    <div v-else class="card-talk__start" data-test="card-talk-start">
      <BaseEmpty v-if="detail.handler">{{ t("card.talk.reading") }}</BaseEmpty>
      <BaseEmpty v-else>{{ t("card.talk.noHandler") }}</BaseEmpty>
      <div v-if="asks.length" class="card-talk-asks__tail">
        <CardTalkAsk v-for="a in asks" :key="a.id" v-bind="bubble(a)" @update:drafts="(d) => keep(a.id, d)" @update:contexts="(c) => (contexts = c)" @pick="pick" @send="send" @other="aim" />
      </div>
      <CardTalkField v-model:message="message" v-model:files="files" v-bind="field" @tell="emit('tell')" @reply="reply" @note="note" @dismiss="other ? (other = null) : (dismissed = true)" />
    </div>
  </div>
</template>
