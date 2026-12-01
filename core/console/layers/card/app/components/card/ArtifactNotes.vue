<script setup lang="ts">
// What a code review inserts under a unit of a text (a line of the Source view, a block of the Formatted one): the threads of the comments
// already sent whose last line is in it, then those that wait in the card's buffer, « En attente », each editable and deletable in place
// (`amend`, `discard`, by its place in the buffer, `index`), and, when the Director marked lines ending there, the field to write one (`range`):
// its − and + shorten or lengthen the range by one unit (`step`), and its 👍 👎 mark it when `marks`. The comment is emitted (`add`, with its mark if any); the buffer is the card's.
import type { CardArtifact } from "../../utils/cards";
import type { CardFeedbackItem } from "../../utils/cardFeedback";
import type { Voice } from "~/utils/persona";
const { shortTime } = useFormat();
const { t } = useI18n();
type Note = { line?: number; end_line?: number | null };
type Queued = Pick<CardFeedbackItem, "line" | "end_line" | "text" | "attached" | "mark"> & { index: number };
const props = defineProps<{ name: string; who: Voice; sent: readonly (CardArtifact["comments"][number])[]; queued: readonly Queued[]; marks?: boolean; armed?: boolean; range?: { line: number; end_line: number } | null; canShrink?: boolean; canGrow?: boolean }>();
const emit = defineEmits<{ add: [text: string, files: File[], mark?: "conform" | "adjust"]; cancel: []; step: [by: 1 | -1]; amend: [index: number, text: string, files?: File[]]; discard: [index: number] }>();
const many = (c: Note) => !!c.end_line && c.end_line > (c.line ?? 0);
/** A thread says its lines only when there are several: one line is the one right above it. */
const span = (c: Note) => (many(c) ? t("card.review.onLines", { from: c.line ?? 0, to: c.end_line ?? 0 }) : undefined);
const head = computed(() => (!props.range ? "" : many(props.range) ? t("card.review.commentLines", { from: props.range.line, to: props.range.end_line }) : t("card.review.commentLine", { line: props.range.line })));
const label = computed(() => (props.range ? `${props.name}:${cardSpanText(props.range, "-")}` : props.name));
</script>

<template>
  <div class="card-notes" data-test="source-notes">
    <CardReviewNote v-for="(c, j) in sent" :key="`s${j}`" :who="{ name: c.actor_name, face: null }" :text="c.text" :mark="c.mark ?? undefined" line :at="shortTime(c.at)" :span="span(c)" data-test="source-note-sent" />
    <CardReviewNote
      v-for="c in queued" :key="`q${c.index}`" :who="who" :text="c.text" pending :mark="c.mark" line :span="span(c)" :files="c.attached" data-test="source-note-queued"
      @amend="(text, files) => emit('amend', c.index, text, files)" @discard="emit('discard', c.index)"
    />
    <CardReviewForm
      v-if="range" :head="head" :label="t('card.diff.yourCommentOn', { label })" :placeholder="many(range) ? t('card.diff.placeholderRange') : t('card.diff.placeholder')" surface="file-line"
      :span="many(range) ? t('card.diff.manyLines', { span: cardSpanText(range) }) : t('card.diff.oneLine', { line: range.line })" :marks="marks" :armed="armed" :can-shrink="canShrink" :can-grow="canGrow"
      data-test="source-composer" @add="(text, files, mark) => emit('add', text, files, mark)" @cancel="emit('cancel')" @step="(by) => emit('step', by)"
    />
  </div>
</template>
