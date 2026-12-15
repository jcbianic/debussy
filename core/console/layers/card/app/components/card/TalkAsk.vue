<script setup lang="ts">
// A question of the card's handler, a bubble at the end of the conversation: by its author, what it says (markdown) and, while it waits, in the
// human accent, « Attend ta réponse · depuis 12 min », with « Répondre à celle-ci » unless it is what the field answers (`target`). Once
// answered, the accent is out and the answer is shown under it. A questionnaire (`ask.questionnaire`) is its steps, in the `inline` look (the thread's field writes
// the free text of « Autre… »); the drafts and the contexts are the page's (`v-model:drafts`, those of this deposit, `v-model:contexts`). A line the Director may not answer says who does. Presenter: the asks and
// the target are `cardTalkAsks` and `cardTalkTarget`'s.
import type { CardTalkAsk as Ask } from "../../utils/cardTalk";
import type { CardAnswerDraft } from "../../utils/cardDrafts";
import type { CardQuestion } from "../../utils/cards";

const { t } = useI18n();
const { lasting } = useFormat();
const props = defineProps<{ ask: Ask; target: boolean; clock: () => number; busy?: boolean; failure?: string }>();
// How long it waits, from the page's clock in a computed: a tick redraws the bubble only when the word changes.
const waits = computed(() => (props.ask.state === "pending" ? t("card.asks.waits", { time: lasting(cardAge(props.ask.at, props.clock())) }) : ""));
const emit = defineEmits<{ pick: [id: number]; send: [artifact: number, answers: { question: string; option: string; note: string }[], closing: string, files: File[]]; other: [artifact: number, question: CardQuestion] }>();
const drafts = defineModel<Record<string, CardAnswerDraft>>("drafts", { default: () => ({}) });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const voice = computed(() => ({ name: props.ask.who, face: null }));
const answerable = computed(() => !!props.ask.line?.answerable.length);
</script>

<template>
  <article class="card-talk-ask" :data-state="ask.state" :data-target="target || undefined" :data-ask="ask.id" :data-test="`card-ask-${ask.id}`">
    <BasePersona :voice="voice">
      <BaseBubble side="in">
        <p class="card-talk-ask__state" data-test="card-ask-state">
          <template v-if="ask.state === 'pending'"><UIcon name="i-lucide-message-circle-question" />{{ waits }}</template>
          <template v-else><UIcon name="i-lucide-check" />{{ t("card.asks.done") }}</template>
        </p>
        <template v-if="ask.questionnaire">
          <p class="card-talk-ask__text"><b>{{ ask.text }}</b></p>
          <CardQuestionSteps
            v-model:drafts="drafts" v-model:contexts="contexts" compact inline shortcut :questions="ask.questionnaire.questions" :deposit="ask.questionnaire.deposit" :busy="busy ?? false"
            :send-label="t('card.questionnaire.send')" :done-label="t('card.questionnaire.done')"
            @send="(a, c, f) => emit('send', ask.id, a, c, f)" @other="(q) => emit('other', ask.id, q)"
          />
          <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
        </template>
        <BaseMarkdown v-else :text="ask.text" class="card-talk-ask__text" />
        <p v-if="ask.answer" class="card-talk-ask__answer" data-test="card-ask-answer"><b>{{ ask.answer.label }}</b><span>{{ ask.answer.text }}</span></p>
        <p v-else-if="!answerable" class="card-talk-ask__other" data-test="card-ask-other">{{ t("card.asks.other") }}</p>
        <UButton v-else-if="!target" size="xs" color="neutral" variant="outline" icon="i-lucide-corner-down-left" :label="t('card.asks.pick')" data-test="card-ask-pick" @click="emit('pick', ask.id)" />
      </BaseBubble>
    </BasePersona>
  </article>
</template>
