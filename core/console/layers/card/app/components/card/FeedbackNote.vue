<script setup lang="ts">
// One annotation waiting in the card's buffer, as the rail draws it: its number (the same in the text), its kind in colour (a comment, validated, invalidated),
// where it was made (`anchor`: `L5`, `L5–7`, the whole), what it quotes and what it says. The pencil edits it in place (`amend`), the trash drops it (`discard`),
// both shown on hover. A `strike` (a deletion proposed, magenta) quotes what it would remove, struck: its reason is optional (« Ajouter une raison » opens the same field) and « Annuler » takes it out (`discard`). Hovering the card says so (`hover`, for the text to light its passage) and a click on its anchor goes to the passage (`go`); `focused`
// says the passage is the one hovered. The `flags` slot says what keeps it from being sent. Presenter: the edit field is its own.
const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ n: number; anchor: string; text: string; quote?: string; mark?: "conform" | "adjust"; strike?: boolean; files?: readonly string[]; focused?: boolean; sendable?: boolean }>();
const emit = defineEmits<{ amend: [text: string, files?: File[]]; discard: []; hover: [on: boolean]; go: [] }>();
const kind = computed(() => (props.strike ? "strike" : props.mark ?? "comment"));
const kinds = { comment: tk("card.feedback.kind.comment"), conform: tk("card.feedback.kind.conform"), adjust: tk("card.feedback.kind.adjust"), strike: tk("card.feedback.kind.strike") };
const editing = ref(false);
const draft = ref("");
const attached = ref<File[]>([]);
function edit() { draft.value = props.text; attached.value = []; editing.value = true; }
function save() {
  const text = draft.value.trim();
  if (!text && !props.mark && !props.strike) return;   // a mark, a strike may lose all their words
  emit("amend", text, attached.value.length ? attached.value : undefined);
  editing.value = false;
}
</script>

<template>
  <article class="card-note" :data-kind="kind" :data-focus="focused || undefined" :data-sendable="sendable !== false || undefined" data-test="card-buffered" @mouseenter="emit('hover', true)" @mouseleave="emit('hover', false)">
    <header class="card-note__head">
      <b class="card-note__n num" data-test="note-n">{{ n }}</b>
      <UIcon v-if="strike" name="i-lucide-strikethrough" class="icon-s card-note__icon" /><span class="card-note__kind" data-test="note-kind">{{ tongue.label(kinds[kind]) }}</span>
      <button type="button" class="card-note__at" :title="t('card.feedback.goTo')" data-test="note-go" @click="emit('go')"><span data-test="note-anchor">{{ anchor }}</span></button>
      <span v-if="!editing" class="card-note__acts">
        <button type="button" :aria-label="t('card.review.edit')" :title="t('card.review.edit')" data-test="note-edit" @click="edit"><UIcon name="i-lucide-pencil" class="icon-s" /></button>
        <button v-if="!strike" type="button" :aria-label="t('card.review.delete')" :title="t('card.review.delete')" data-test="note-delete" @click="emit('discard')"><UIcon name="i-lucide-trash-2" class="icon-s" /></button>
      </span>
    </header>
    <q v-if="quote" class="card-note__quote mono" data-test="note-quote">{{ quote }}</q>
    <form v-if="editing" class="card-review-form__body" data-test="note-editing" @submit.prevent="save">
      <BaseComposer v-model="draft" v-model:files="attached" surface="review-line" mode="form" :aria-label="t('card.review.editLabel')" autofocus @keydown.esc="editing = false" @submit="save" />
      <div class="card-review-form__foot">
        <span class="card-review-form__acts">
          <UButton type="button" size="sm" color="neutral" variant="outline" :label="t('card.cancel')" data-test="note-cancel" @click="editing = false" />
          <UButton type="submit" size="sm" color="success" :label="t('card.review.update')" :disabled="!draft.trim() && !mark && !strike" data-test="note-save" />
        </span>
      </div>
    </form>
    <p v-else-if="text" class="card-note__text" data-test="note-text">{{ text }}</p>
    <button v-else-if="strike" type="button" class="card-note__reason" data-test="note-reason" @click="edit">{{ t("card.feedback.reason") }}</button>
    <small v-if="files?.length" class="card-thread__files" data-test="note-files"><UIcon name="i-lucide-paperclip" class="icon-s" />{{ files.join(", ") }}</small>
    <button v-if="strike" type="button" class="card-note__reason" data-test="note-strike-cancel" @click="emit('discard')">{{ t("card.cancel") }}</button>
    <slot name="flags" />
  </article>
</template>
