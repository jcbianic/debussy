<script setup lang="ts">
// A question with the answer the Director gave, read only: what an older deposit and a finished questionnaire both draw.
// A free text (no option) reads « Autre : « … » »; an option may carry a note.
import type { CardShelf } from "../../utils/cards";

type Question = CardShelf["versions"][number]["deposits"][number]["questions"][number];
defineProps<{ question: Question }>();
</script>

<template>
  <article class="card-question" :data-test="`card-answered-${question.id}`">
    <h3>{{ question.text }}</h3>
    <p v-if="question.answer" class="card-question__answer">
      <UIcon name="i-lucide-message-circle-reply" />
      <span v-if="question.answer.label || !question.answer.note"><b>{{ question.answer.actor_name }}</b> a répondu<template v-if="question.answer.label"> : {{ question.answer.label }}</template></span>
      <span v-else><b>{{ question.answer.actor_name }}</b> a répondu : Autre : « {{ question.answer.note }} »</span>
    </p>
    <blockquote v-if="question.answer?.label && question.answer.note" class="card-line__note">{{ question.answer.note }}</blockquote>
  </article>
</template>
