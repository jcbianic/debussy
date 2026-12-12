<script setup lang="ts">
// The region of a link tab (ADR 0104 D3): the list of its links, and the merge of the pull requests among them, which it acts itself (useCardMerge) as DiffRegion does for the Diff tab.
// The page reads the links' states (its rail and its header read them too) and the review; once a merge is done, this asks it to read the states again (`merged`). CardVersions presents.
import type { CardFeedbackItem, CardReview } from "../../utils/cardFeedback";
import type { CardLinkState, CardShelf } from "../../utils/cards";
import type { Voice } from "~/utils/persona";

const props = defineProps<{ card: string; shelf: CardShelf; links?: Readonly<Record<number, CardLinkState>>; review?: CardReview; who?: Voice }>();
const emit = defineEmits<{ merged: []; buffer: [item: CardFeedbackItem]; amendFeedback: [index: number, text: string, files?: File[]]; discardFeedback: [index: number] }>();
const now = useNow();
const { merging, merge } = useCardMerge(() => props.card, async () => { emit("merged"); });
</script>

<template>
  <CardVersions
    :shelf="shelf" :card="Number(card)" :texts="{}" :links="links" :review="review" :who="who" :merging="merging" :now="now"
    @merge="merge" @buffer="(item) => emit('buffer', item)" @amend-feedback="(i, text, files) => emit('amendFeedback', i, text, files)" @discard-feedback="(i) => emit('discardFeedback', i)"
  />
</template>
