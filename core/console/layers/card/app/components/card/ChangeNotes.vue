<script setup lang="ts">
// What a diff inserts under the last line of a range: the notes already sent, then those waiting in the card's buffer, « En attente », each
// reworded or deleted in place (`amend`, `discard`, by its index in the buffer, passed on as it came), then, when `range` is marked, the field
// to write one (or, with `file`, one on the whole file: no lines, no − nor +), whose − and + (`step`, `canShrink`, `canGrow`) shorten or lengthen the range. The comment is emitted (`add`); the buffer is the
// handler's. Presenter: the notes are `CardReviewNote`, the field `CardReviewForm`, those of the artifacts' review.
import type { CardDiffComment, CardReviewComment } from "../../utils/cards";
import type { Voice } from "~/utils/persona";
const { shortTime } = useFormat();
const { t } = useI18n();
type Lines = { line: number; end_line?: number | null; side: string };
const props = defineProps<{ path: string; who: Voice; sent: readonly CardDiffComment[]; queued: readonly (CardReviewComment & { index: number })[]; range?: { line: number; end_line: number; side: string } | null; file?: boolean; draft?: { text: string; files: File[] }; canShrink?: boolean; canGrow?: boolean; flashed?: (c: Lines) => boolean }>();
const emit = defineEmits<{ add: [text: string, files: File[]]; cancel: []; step: [by: 1 | -1]; amend: [index: number, text: string, files?: File[]]; discard: [index: number]; keep: [text: string, files: File[]] }>();
const many = (c: { line: number; end_line?: number | null }) => !!c.end_line && c.end_line > c.line;
/** A note says its lines only when there are several: one line is the one right above it. */
const span = (c: { line: number; end_line?: number | null }) => (many(c) ? t("card.review.onLines", { from: c.line, to: c.end_line ?? 0 }) : undefined);
const head = computed(() => (props.file ? t("card.diff.commentFile") : !props.range ? "" : many(props.range) ? t("card.review.commentLines", { from: props.range.line, to: props.range.end_line }) : t("card.review.commentLine", { line: props.range.line })));
const label = computed(() => (props.range && !props.file ? `${props.path}:${cardSpanText(props.range, "-")}` : props.path));
</script>

<template>
  <div class="card-notes" data-test="card-notes">
    <CardReviewNote v-for="(c, j) in sent" :key="`s${j}`" :who="{ name: c.actor_name, face: null }" :text="c.text" line :at="shortTime(c.at)" :span="span(c)" :data-flash="flashed?.(c) || undefined" data-test="card-note-sent" />
    <CardReviewNote
      v-for="c in queued" :key="`q${c.index}`" :who="who" :text="c.text" pending line :span="span(c)" :files="c.files?.map((f) => f.name)" :data-flash="flashed?.(c) || undefined" data-test="card-note-queued"
      @amend="(text, files) => emit('amend', c.index, text, files)" @discard="emit('discard', c.index)"
    />
    <CardReviewForm
      v-if="range || file" :head="head" :label="t('card.diff.yourCommentOn', { label })" :placeholder="file ? t('card.diff.placeholderFile') : many(range!) ? t('card.diff.placeholderRange') : t('card.diff.placeholder')" surface="review-line"
      :span="file || !range ? undefined : many(range) ? t('card.diff.manyLines', { span: cardSpanText(range) }) : t('card.diff.oneLine', { line: range.line })" :can-shrink="canShrink" :can-grow="canGrow" :seed="draft?.text" :seed-files="draft?.files"
      data-test="card-composer" @add="(text, files) => emit('add', text, files)" @cancel="emit('cancel')" @step="(by) => emit('step', by)" @keep="(text, files) => emit('keep', text, files)"
    />
  </div>
</template>
