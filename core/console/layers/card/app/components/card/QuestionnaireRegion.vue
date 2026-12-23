<script setup lang="ts">
// Region (ADR 0104 D3): who reads the answers and where the card is say whether they may still be changed; the card is read under the page's own key.
import type { CardAnswerDrafts } from "../../utils/cardDrafts";
import type { CardAnswers, CardShelf } from "../../utils/cards";

const props = defineProps<{ card: string; shelf: CardShelf; busy: boolean; failure: string }>();
const emit = defineEmits<{ answer: [a: CardAnswers] }>();
const drafts = defineModel<CardAnswerDrafts>("drafts", { default: () => ({}) });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const { detail } = useCardFeedback(() => props.card);
const { director } = useDirectorSpeaker();
const edit = computed(() => (detail.value ? cardAnswersEdit(detail.value, props.shelf, director.value?.key ?? "") : "none"));
</script>

<template>
  <CardQuestionnaire v-model:drafts="drafts" v-model:contexts="contexts" :shelf="shelf" :busy="busy" :failure="failure" :edit="edit" @answer="(a) => emit('answer', a)" />
</template>
