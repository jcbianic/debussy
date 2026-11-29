<script setup lang="ts">
// A question of the card's handler, a bubble at the end of the conversation: by its author, what it says (markdown) and, while it waits, in the
// human accent, « Attend ta réponse · depuis 12 min », with « Répondre à celle-ci » unless it is what the field answers (`target`). Once
// answered, the accent is out and the answer is shown under it. A line the Director may not answer says who does. Presenter: the asks and
// the target are `cardTalkAsks` and `cardTalkTarget`'s.
import type { CardTalkAsk } from "../../utils/cardTalk";

const { t } = useI18n();
const { lasting } = useFormat();
const props = defineProps<{ ask: CardTalkAsk; target: boolean; now: number }>();
const emit = defineEmits<{ pick: [id: number] }>();
const voice = computed(() => ({ name: props.ask.who, face: null }));
const answerable = computed(() => !!props.ask.line?.answerable.length);
</script>

<template>
  <article class="card-talk-ask" :data-state="ask.state" :data-target="target || undefined" :data-ask="ask.id" :data-test="`card-ask-${ask.id}`">
    <BasePersona :voice="voice">
      <BaseBubble side="in">
        <p class="card-talk-ask__state" data-test="card-ask-state">
          <template v-if="ask.state === 'pending'"><UIcon name="i-lucide-message-circle-question" />{{ t("card.asks.waits", { time: lasting(cardAge(ask.at, now)) }) }}</template>
          <template v-else><UIcon name="i-lucide-check" />{{ t("card.asks.done") }}</template>
        </p>
        <BaseMarkdown :text="ask.text" class="card-talk-ask__text" />
        <p v-if="ask.answer" class="card-talk-ask__answer" data-test="card-ask-answer"><b>{{ ask.answer.label }}</b><span>{{ ask.answer.text }}</span></p>
        <p v-else-if="!answerable" class="card-talk-ask__other" data-test="card-ask-other">{{ t("card.asks.other") }}</p>
        <UButton v-else-if="!target" size="xs" color="neutral" variant="outline" icon="i-lucide-corner-down-left" :label="t('card.asks.pick')" data-test="card-ask-pick" @click="emit('pick', ask.id)" />
      </BaseBubble>
    </BasePersona>
  </article>
</template>
