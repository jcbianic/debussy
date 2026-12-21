<script setup lang="ts">
// The comment joins the card's buffer (`add`); nothing is sent. With `marks`, 👍 adds the mark at once, 👎 arms it (a pill, « Pourquoi ? ») and `armed` opens the field with it already armed. Échap then keeps the mark alone; with none armed it cancels. Presenter.
import type { ComposerSurface } from "~/utils/reword";
const { t } = useI18n();
const props = defineProps<{ head: string; label: string; placeholder: string; seed?: string; seedFiles?: readonly File[]; surface: ComposerSurface; marks?: boolean; armed?: boolean; span?: string; canShrink?: boolean; canGrow?: boolean }>();
const emit = defineEmits<{ add: [text: string, files: File[], mark?: "conform" | "adjust"]; cancel: []; step: [by: 1 | -1]; keep: [text: string, files: File[]] }>();
const draft = ref(props.seed ?? "");
const attached = ref<File[]>([...(props.seedFiles ?? [])]);
watch([draft, attached], () => emit("keep", draft.value, attached.value), { deep: true });
const armed = ref(!!props.armed && !!props.marks);
watch(() => props.armed, (now) => { armed.value = !!now && !!props.marks; });
function add(mark?: "conform" | "adjust") {
  const text = draft.value.trim();
  const m = mark ?? (armed.value ? "adjust" : undefined);
  if (!text && !m) return;
  if (m) emit("add", text, attached.value, m); else emit("add", text, attached.value);
  draft.value = "";
  attached.value = [];
  armed.value = false;
}
const escape = () => (armed.value ? add() : emit("cancel"));
</script>

<template>
  <form class="card-thread card-review-form" data-composing data-test="review-form" @submit.prevent="add()">
    <p class="card-thread__span" data-test="review-form-head">{{ head }}</p>
    <div class="card-review-form__body">
      <BaseComposer v-model="draft" v-model:files="attached" :surface="surface" mode="form" :aria-label="label" :placeholder="armed ? t('card.review.why') : placeholder" autofocus @keydown.esc="escape" @submit="add()" />
      <div class="card-review-form__foot">
        <span v-if="span" class="card-review-form__span" role="group" :aria-label="t('card.source.span')">
          <button type="button" :disabled="!canShrink" :aria-label="t('card.source.shrink')" data-test="source-shrink" @click="emit('step', -1)">−</button>
          <small data-test="source-span">{{ span }}</small>
          <button type="button" :disabled="!canGrow" :aria-label="t('card.source.grow')" data-test="source-grow" @click="emit('step', 1)">+</button>
        </span>
        <span v-if="marks" class="card-review-form__marks" role="group">
          <button type="button" class="card-review-form__judge" data-mark="conform" :aria-label="t('card.review.validate')" :title="t('card.review.validate')" data-test="review-form-conform" @click="add('conform')"><UIcon name="i-lucide-thumbs-up" class="icon-s" /></button>
          <button type="button" class="card-review-form__judge" data-mark="adjust" :aria-pressed="armed" :aria-label="t('card.review.invalidate')" :title="t('card.review.invalidate')" data-test="review-form-adjust" @click="armed = !armed"><UIcon name="i-lucide-thumbs-down" class="icon-s" /></button>
          <b v-if="armed" class="card-thread__mark" data-mark="adjust" :title="t('card.review.markAlone')" data-test="review-form-armed"><UIcon name="i-lucide-thumbs-down" class="icon-s" /> {{ t("card.review.invalidated") }}</b>
        </span>
        <span class="card-review-form__acts">
          <UButton type="button" size="sm" color="neutral" variant="outline" :label="t('card.cancel')" data-test="review-form-cancel" @click="emit('cancel')" />
          <UButton type="submit" size="sm" color="success" :disabled="!draft.trim() && !armed" data-test="review-form-add">{{ t("card.review.add") }}<span class="card-review-form__keys" aria-hidden="true" data-test="review-form-keys"><UKbd v-for="(k, i) in kbds('meta+enter')" :key="i" :value="k" /></span></UButton>
        </span>
      </div>
    </div>
  </form>
</template>
