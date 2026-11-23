<script setup lang="ts">
// The field a code review opens in line, under what it comments: what it is on in its head (`head`: « Commenter les lignes 7 à 9 »), the text
// (BaseComposer, which arrives with `seed`), then « Annuler » and « Ajouter à la revue »: the comment joins the card's buffer (`add`), nothing is
// sent. On lines, the − and + of its foot (`span`, `canShrink`, `canGrow`, `step`) shorten or lengthen the range by one unit, the way a touch
// screen marks several lines. Presenter.
import type { ComposerSurface } from "~/utils/reword";
const { t } = useI18n();
const props = defineProps<{ head: string; label: string; placeholder: string; seed?: string; surface: ComposerSurface; span?: string; canShrink?: boolean; canGrow?: boolean }>();
const emit = defineEmits<{ add: [text: string, files: File[]]; cancel: []; step: [by: 1 | -1] }>();
const draft = ref(props.seed ?? "");
const attached = ref<File[]>([]);
function add() {
  const text = draft.value.trim();
  if (!text) return;
  emit("add", text, attached.value);
  draft.value = "";
  attached.value = [];
}
</script>

<template>
  <form class="card-thread card-review-form" data-composing data-test="review-form" @submit.prevent="add">
    <p class="card-thread__span" data-test="review-form-head">{{ head }}</p>
    <div class="card-review-form__body">
      <BaseComposer v-model="draft" v-model:files="attached" :surface="surface" mode="form" :aria-label="label" :placeholder="placeholder" autofocus @keydown.esc="emit('cancel')" @submit="add" />
      <div class="card-review-form__foot">
        <span v-if="span" class="card-review-form__span" role="group" :aria-label="t('card.source.span')">
          <button type="button" :disabled="!canShrink" :aria-label="t('card.source.shrink')" data-test="source-shrink" @click="emit('step', -1)">−</button>
          <small data-test="source-span">{{ span }}</small>
          <button type="button" :disabled="!canGrow" :aria-label="t('card.source.grow')" data-test="source-grow" @click="emit('step', 1)">+</button>
        </span>
        <span class="card-review-form__acts">
          <UButton type="button" size="sm" color="neutral" variant="outline" :label="t('card.cancel')" data-test="review-form-cancel" @click="emit('cancel')" />
          <UButton type="submit" size="sm" color="success" :label="t('card.review.add')" :disabled="!draft.trim()" data-test="review-form-add" />
        </span>
      </div>
    </div>
  </form>
</template>
