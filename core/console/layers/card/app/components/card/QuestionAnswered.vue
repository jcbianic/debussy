<script setup lang="ts">
// A question with the answer the Director gave, read only: what an older deposit and a finished questionnaire both draw.
// A free text (no option) reads « Autre : « … » »; an option may carry a note. Its title, description and wider context are the question's head
// (`CardQuestionHead`), unfolded or not as the page says (`v-model:open`).
import type { CardShelf } from "../../utils/cards";

type Question = CardShelf["versions"][number]["deposits"][number]["questions"][number];
defineProps<{ question: Question; shortcut?: boolean }>();
const open = defineModel<boolean>("open", { default: false });
</script>

<template>
  <article class="card-question" :data-test="`card-answered-${question.id}`">
    <CardQuestionHead v-model:open="open" :question="question" :shortcut="shortcut" />
    <p v-if="question.answer" class="card-question__answer">
      <UIcon name="i-lucide-message-circle-reply" />
      <i18n-t v-if="question.answer.label" keypath="card.answered.saidLabel" tag="span"><template #who><b>{{ question.answer.actor_name }}</b></template><template #label>{{ question.answer.label }}</template></i18n-t>
      <i18n-t v-else-if="!question.answer.note" keypath="card.answered.said" tag="span"><template #who><b>{{ question.answer.actor_name }}</b></template></i18n-t>
      <i18n-t v-else keypath="card.answered.saidOther" tag="span"><template #who><b>{{ question.answer.actor_name }}</b></template><template #note>{{ question.answer.note }}</template></i18n-t>
    </p>
    <blockquote v-if="question.answer?.label && question.answer.note" class="card-line__note">{{ question.answer.note }}</blockquote>
  </article>
</template>
