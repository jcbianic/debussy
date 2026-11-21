<script setup lang="ts">
// What a question says of itself, wherever it is drawn (the step, an answered question): its title, its description (`context`, always
// there, in Markdown), then, only if it has one, the folded « Contexte élargi » (`background`, in Markdown, its headings under the h3).
// It keeps no state: the page does (`v-model:open`). `shortcut`: the key that unfolds every wider context is bound, so the fold names it.
import type { CardQuestion } from "../../utils/cards";

const { t } = useI18n();
defineProps<{ question: Pick<CardQuestion, "id" | "text" | "context" | "background">; shortcut?: boolean }>();
const open = defineModel<boolean>("open", { default: false });
</script>

<template>
  <div class="card-question__head" data-test="card-question-head">
    <h3>{{ question.text }}</h3>
    <div v-if="question.context" class="card-question__context"><BaseMarkdown :text="question.context" :under="3" /></div>
    <BaseDisclosure v-if="question.background" v-model:open="open" :label="t('card.question.context')" :shortcut="shortcut ? 'c' : undefined" :data-test="`card-context-${question.id}`">
      <BaseMarkdown :text="question.background" :under="3" />
    </BaseDisclosure>
  </div>
</template>
