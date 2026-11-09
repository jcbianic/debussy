<script setup lang="ts">
// A questionnaire on a card: its questions, the newest deposit first, each with its context, its options (the one the orchestrator
// recommends marked, and why), and its last answer; the Director answers with an option, a note, or both (`answer`), again if they
// change their mind. An answer is told to the orchestrator and moves nothing.
import type { CardAnswer, CardShelf } from "../../utils/cards";

const props = defineProps<{ shelf: CardShelf; busy: boolean; failure: string }>();
const emit = defineEmits<{ answer: [a: CardAnswer] }>();
const notes = ref<Record<string, string>>({});
const deposits = computed(() => [...props.shelf.versions].reverse().flatMap((v) => [...v.deposits].reverse()));
const keyOf = (artifact: number, question: string) => `${artifact}:${question}`;
function answer(artifact: number, question: string, option: string) {
  const k = keyOf(artifact, question);
  emit("answer", { artifact, question, option, note: (notes.value[k] ?? "").trim() });
  notes.value = { ...notes.value, [k]: "" };
}
</script>

<template>
  <div class="card-questionnaire" data-test="card-questionnaire">
    <BaseEmpty v-if="!deposits.length">Aucune question n'est posée.</BaseEmpty>
    <section v-for="d in deposits" :key="d.id" class="card-questions">
      <p class="card-questions__head">{{ d.name }} · {{ shortTime(d.at) }} · {{ d.actor_name }}</p>
      <article v-for="q in d.questions" :key="q.id" class="card-question" :data-open="!q.answer || undefined" :data-test="`card-question-${q.id}`">
        <h3>{{ q.text }}</h3>
        <p v-if="q.context" class="card-question__context">{{ q.context }}</p>
        <p v-if="q.answer" class="card-question__answer" data-test="card-answer">
          <UIcon name="i-lucide-message-circle-reply" />
          <span><b>{{ q.answer.actor_name }}</b> a répondu<template v-if="q.answer.label"> : {{ q.answer.label }}</template></span>
        </p>
        <blockquote v-if="q.answer?.note" class="card-line__note">{{ q.answer.note }}</blockquote>
        <UTextarea v-model="notes[keyOf(d.id, q.id)]" class="field-wide" :rows="1" placeholder="Une note, pour l'orchestrateur" :data-test="`card-answer-note-${q.id}`" />
        <div class="card-options">
          <UButton
            v-for="o in q.options" :key="o.id" size="sm" :color="q.answer?.option === o.id ? 'primary' : 'neutral'" :variant="q.answer?.option === o.id ? 'solid' : 'outline'"
            :label="o.id === q.recommend ? `${o.label} (conseillée)` : o.label" :loading="busy" :data-test="`card-answer-${q.id}-${o.id}`" @click="answer(d.id, q.id, o.id)"
          />
          <UButton size="sm" color="neutral" variant="ghost" label="La note seule" :disabled="!(notes[keyOf(d.id, q.id)] ?? '').trim()" :loading="busy" @click="answer(d.id, q.id, '')" />
        </div>
        <p v-if="q.recommend && q.why" class="card-question__why">Conseillée : {{ q.why }}</p>
      </article>
    </section>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  </div>
</template>
