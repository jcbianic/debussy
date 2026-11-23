<script setup lang="ts">
// What sits under a unit of a text (a line of the Source view, a block of the Formatted one): the comments already sent whose last line is in
// it, then those queued, and, when the Director marked lines ending there, the field to write the comment (`range`). The − and + of the field
// (the touch screen's way of marking lines) shorten or lengthen the range by one unit: `step`. The comment is written once here and emitted
// (`add`); the buffer is the card's. Each note is a card of its own: its state first (sent, by whom and when; or queued, not sent yet), the lines
// it aims at, the first of them quoted, then its text.
import type { CardArtifact, CardFeedbackItem } from "../../utils/cards";
const { shortTime } = useFormat();
const { t } = useI18n();
type Note = { line?: number; end_line?: number | null };
const props = defineProps<{ name: string; sent: readonly (CardArtifact["comments"][number])[]; queued: readonly Pick<CardFeedbackItem, "line" | "end_line" | "text" | "files" | "quote">[]; range?: { line: number; end_line: number } | null; canShrink?: boolean; canGrow?: boolean }>();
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
    <article v-for="(c, j) in sent" :key="`s${j}`" class="card-note" data-test="source-note-sent">
      <header class="card-note__head"><span class="card-note__state"><UIcon name="i-lucide-check" class="icon-s" />{{ t("card.diff.sent", { who: c.actor_name, at: shortTime(c.at) }) }}</span><span class="card-note__span">{{ span(c) }}</span></header>
      <q v-if="c.anchor" class="card-note__quote">{{ c.anchor }}</q>
      <p class="card-note__text">{{ c.text }}</p>
    </article>
    <article v-for="(c, j) in queued" :key="`q${j}`" class="card-note" data-queued data-test="source-note-queued">
      <header class="card-note__head"><span class="card-note__state"><UIcon name="i-lucide-clock" class="icon-s" />{{ t("card.diff.queued") }}</span><span class="card-note__span">{{ span(c) }}</span></header>
      <q v-if="c.quote" class="card-note__quote">{{ c.quote }}</q>
      <p class="card-note__text">{{ c.text }}</p>
      <small v-if="c.files?.length" class="card-note__files" data-test="source-note-files"><UIcon name="i-lucide-paperclip" class="icon-s" />{{ c.files.map((f) => f.name).join(", ") }}</small>
    </article>
    <form v-if="range" class="card-composer card-note" data-composing data-test="source-composer" @submit.prevent="add">
      <BaseComposer v-model="draft" v-model:files="attached" surface="file-line" mode="form" :aria-label="t('card.diff.yourCommentOn', { label })" :placeholder="range.end_line > range.line ? t('card.diff.placeholderRange') : t('card.diff.placeholder')" autofocus @keydown.esc="emit('cancel')" @submit="add" />
      <div class="card-composer__row">
        <UButton type="submit" size="sm" icon="i-lucide-list-plus" :label="t('card.diff.enqueue')" :disabled="!draft.trim()" data-test="source-queue" />
        <UButton type="button" size="sm" color="neutral" variant="ghost" :label="t('card.cancel')" @click="emit('cancel')" />
        <span class="card-composer__span" role="group" :aria-label="t('card.source.span')">
          <button type="button" :disabled="!canShrink" :aria-label="t('card.source.shrink')" data-test="source-shrink" @click="emit('step', -1)">−</button>
          <small data-test="source-span">{{ span(range) }}</small>
          <button type="button" :disabled="!canGrow" :aria-label="t('card.source.grow')" data-test="source-grow" @click="emit('step', 1)">+</button>
        </span>
      </div>
    </form>
  </div>
</template>
