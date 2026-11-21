<script setup lang="ts">
// The lines of a card's journal that wait for an answer (its type says which kind answers which), each a dashed ticket: what it says,
// who wrote it and since when, and, when the Director may answer it, a text and a button per kind he may answer with (one is just
// « Répondre »). The answer names the line it answers (`reply`: its kind, its place, its text) and the ticket goes when it is
// written. One the Director may not answer says who does. The card computes what waits and who may answer; this draws it and says
// what was written. Not a questionnaire's questions (CardQuestionnaire): those are settled by a reply of the core's, an avis.
import type { CardReply, CardWaitingLine } from "../../utils/cards";

const { t } = useI18n();
const { lasting } = useFormat();
defineProps<{ lines: readonly CardWaitingLine[]; now: number; busy: boolean; failure: string }>();
const emit = defineEmits<{ reply: [reply: CardReply] }>();
const texts = ref<Record<number, string>>({});
const written = (place: number) => (texts.value[place] ?? "").trim();
</script>

<template>
  <section class="card-tickets" :aria-label="t('card.waiting.label')" data-test="card-waiting">
    <article v-for="w in lines" :key="w.id" class="card-ticket" :data-answerable="w.answerable.length > 0 || undefined" :data-test="`card-ticket-${w.id}`">
      <p class="card-ticket__title">
        <UIcon name="i-lucide-message-circle-question" />
        <b>{{ w.label }}</b>
        <small class="num">· {{ t("card.waiting.since", { who: w.actor_name, time: lasting(cardAge(w.at, now)) }) }}</small>
      </p>
      <BaseMarkdown :text="w.text" class="card-ticket__text" />
      <div v-if="w.answerable.length" class="card-decision__act">
        <UTextarea v-model="texts[w.id]" class="field-wide" :rows="2" :placeholder="t('card.waiting.reply')" :data-test="`card-reply-${w.id}`" />
        <div class="card-options">
          <UButton
            v-for="k in w.answerable" :key="k.id" size="sm" color="primary" :label="w.answerable.length > 1 ? k.label : t('card.waiting.answer')" :loading="busy"
            :disabled="!written(w.id)" :data-test="`card-reply-${w.id}-${k.id}`" @click="emit('reply', { kind: k.id, to: w.id, text: written(w.id) })"
          />
        </div>
      </div>
      <p v-else class="card-ticket__other" data-test="card-ticket-other">{{ t("card.waiting.other") }}</p>
    </article>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  </section>
</template>
