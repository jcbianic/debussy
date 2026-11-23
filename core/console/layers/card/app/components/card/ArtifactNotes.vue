<script setup lang="ts">
// What sits under a unit of a text (a line of the Source view, a block of the Formatted one): the comments already sent whose last line is in
// it, then those queued, and, when the Director marked lines ending there, the field to write the comment (`range`). The − and + of the field
// (the touch screen's way of marking lines) shorten or lengthen the range by one unit: `step`. The comment is written once here and emitted
// (`add`); the buffer is the card's.
import type { CardArtifact, CardFeedbackItem } from "../../utils/cards";
const { shortTime } = useFormat();
const { t } = useI18n();
type Note = { line?: number; end_line?: number | null };
const props = defineProps<{ name: string; sent: readonly (CardArtifact["comments"][number])[]; queued: readonly Pick<CardFeedbackItem, "line" | "end_line" | "text" | "files">[]; range?: { line: number; end_line: number } | null; canShrink?: boolean; canGrow?: boolean }>();
const emit = defineEmits<{ add: [text: string, files: File[]]; cancel: []; step: [by: 1 | -1] }>();
const draft = ref("");
const attached = ref<File[]>([]);
const many = (c: Note) => !!c.end_line && c.end_line > (c.line ?? 0);
const span = (c: Note) => (many(c) ? t("card.diff.manyLines", { span: cardSpanText({ line: c.line ?? 0, end_line: c.end_line }) }) : t("card.diff.oneLine", { line: c.line ?? 0 }));
const label = computed(() => (props.range ? `${props.name}:${cardSpanText(props.range, "-")}` : props.name));
function add() {
  const text = draft.value.trim();
  if (!text) return;
  emit("add", text, attached.value);
  draft.value = "";
  attached.value = [];
}
</script>

<template>
  <div class="card-notes" data-test="source-notes">
    <p v-for="(c, j) in sent" :key="`s${j}`" class="card-note" data-test="source-note-sent"><small>{{ t("card.diff.sent", { who: c.actor_name, at: shortTime(c.at) }) }}<template v-if="many(c)"> · {{ span(c) }}</template></small>{{ c.text }}</p>
    <p v-for="(c, j) in queued" :key="`q${j}`" class="card-note" data-queued data-test="source-note-queued"><small>{{ t("card.diff.queued") }}<template v-if="many(c)"> · {{ span(c) }}</template></small>{{ c.text }}<small v-if="c.files?.length" data-test="source-note-files"> · {{ c.files.map((f) => f.name).join(", ") }}</small></p>
    <form v-if="range" class="card-composer" data-test="source-composer" @submit.prevent="add">
      <BaseComposer v-model="draft" v-model:files="attached" surface="file-line" mode="form" :aria-label="t('card.diff.yourCommentOn', { label })" :placeholder="range.end_line > range.line ? t('card.diff.placeholderRange') : t('card.diff.placeholder')" autofocus @keydown.esc="emit('cancel')" @submit="add" />
      <div class="card-composer__row">
        <button type="submit" class="card-composer__go" :disabled="!draft.trim()" data-test="source-queue">{{ t("card.diff.enqueue") }}</button>
        <button type="button" @click="emit('cancel')">{{ t("card.cancel") }}</button>
        <span class="card-composer__span" role="group" :aria-label="t('card.source.span')">
          <button type="button" :disabled="!canShrink" :aria-label="t('card.source.shrink')" data-test="source-shrink" @click="emit('step', -1)">−</button>
          <small data-test="source-span">{{ span(range) }}</small>
          <button type="button" :disabled="!canGrow" :aria-label="t('card.source.grow')" data-test="source-grow" @click="emit('step', 1)">+</button>
        </span>
        <small>{{ t("card.diff.hint") }}</small>
      </div>
    </form>
  </div>
</template>
