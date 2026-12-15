<script setup lang="ts">
// One comment of a review, drawn as a code review draws it: a bordered thread, the lines it aims at in its head when there are several (`span`),
// then who wrote it (a face, a name) and, while it waits in the card's buffer, the label « En attente » and a menu ⋯ to edit it in place or delete
// it (`amend`, `discard`; not when `readonly`, as in the margin); once sent, when it was. `n` and `kind` put a numbered, tinted badge in its head (the rail's number), `struck` the words a deletion strikes. What it says comes last, with the names of its files. `context` is a line above the head (the
// rail says there which file and lines a comment is on). Presenter: the menu and the edit field are its own.
import type { Voice } from "~/utils/persona";

const { t } = useI18n();
const props = defineProps<{ who: Voice; text: string; pending?: boolean; at?: string; span?: string; files?: readonly string[]; mark?: "conform" | "adjust"; line?: boolean; n?: number; kind?: string; readonly?: boolean; struck?: string }>();
const emit = defineEmits<{ amend: [text: string, files?: File[]]; discard: [] }>();
const menu = ref(false);
const editing = ref(false);
const draft = ref("");
const attached = ref<File[]>([]);
function edit() { menu.value = false; draft.value = props.text; attached.value = []; editing.value = true; }
function save() {
  const text = draft.value.trim();
  if (!text && !props.mark) return;   // a comment that carries a mark may lose all its words
  emit("amend", text, attached.value.length ? attached.value : undefined);   // no file chosen: the comment keeps those it had
  editing.value = false;
}
/** A mark on a line of a text reads « validée » / « invalidée »; one on a capture, « conforme » / « à ajuster ». */
const markWord = computed(() => {
  const conform = props.mark === "conform";
  if (props.line) return conform ? t("card.review.validated") : t("card.review.invalidated");
  return conform ? t("card.captures.markConform") : t("card.captures.markAdjust");
});
function drop() { menu.value = false; emit("discard"); }
</script>

<template>
  <article class="card-thread" :data-pending="pending || undefined" data-test="review-note">
    <slot name="context" />
    <p v-if="span" class="card-thread__span" data-test="review-note-span">{{ span }}</p>
    <div class="card-thread__body">
      <header class="card-thread__head">
        <BasePersonaFace :voice="who" size="s" class="card-thread__face" />
        <span v-if="n" class="card-thread__n" :data-kind="kind" data-test="review-note-n">{{ n }}</span>
        <b class="card-thread__who">{{ who.name }}</b>
        <span v-if="pending" class="card-thread__pending" data-test="review-note-pending">{{ t("card.review.pending") }}</span>
        <small v-else-if="at" class="card-thread__at num">{{ at }}</small>
        <UPopover v-if="pending && !editing && !readonly" v-model:open="menu" :content="{ side: 'bottom', align: 'end' }">
          <UButton class="card-thread__menu" size="xs" color="neutral" variant="ghost" icon="i-lucide-ellipsis" :aria-label="t('card.review.menu')" data-test="review-note-menu" />
          <template #content>
            <div class="card-thread__items" role="menu" :aria-label="t('card.review.menu')">
              <button type="button" role="menuitem" class="card-thread__item" data-test="review-note-edit" @click="edit"><UIcon name="i-lucide-pencil" class="icon-s" />{{ t("card.review.edit") }}</button>
              <button type="button" role="menuitem" class="card-thread__item" data-danger data-test="review-note-delete" @click="drop"><UIcon name="i-lucide-trash-2" class="icon-s" />{{ t("card.review.delete") }}</button>
            </div>
          </template>
        </UPopover>
      </header>
      <form v-if="editing" class="card-review-form__body" data-test="review-note-editing" @submit.prevent="save">
        <BaseComposer v-model="draft" v-model:files="attached" surface="review-line" mode="form" :aria-label="t('card.review.editLabel')" autofocus @keydown.esc="editing = false" @submit="save" />
        <div class="card-review-form__foot">
          <span class="card-review-form__acts">
            <UButton type="button" size="sm" color="neutral" variant="outline" :label="t('card.cancel')" data-test="review-note-cancel" @click="editing = false" />
            <UButton type="submit" size="sm" color="success" :label="t('card.review.update')" :disabled="!draft.trim() && !mark" data-test="review-note-save" />
          </span>
        </div>
      </form>
      <template v-else>
        <p class="card-thread__text">
          <del v-if="struck" class="card-thread__struck" data-test="review-note-struck">{{ struck }}</del>{{ struck && (text || mark) ? " · " : "" }}
          <b v-if="mark" class="card-thread__mark" :data-mark="mark"><UIcon :name="mark === 'conform' ? 'i-lucide-thumbs-up' : 'i-lucide-thumbs-down'" class="icon-s" /> {{ markWord }}</b>{{ mark && text ? " · " : "" }}{{ text }}
        </p>
        <small v-if="files?.length" class="card-thread__files" data-test="review-note-files"><UIcon name="i-lucide-paperclip" class="icon-s" />{{ files.join(", ") }}</small>
      </template>
    </div>
  </article>
</template>
