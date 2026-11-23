<script setup lang="ts">
// A comment on an artifact as a whole (an image, a video, a prototype's rendering, a link): the button « Commenter l'ensemble », the field it opens (arriving with `seed`, a video's
// playing time) and, under them, the comments already sent and those queued. The comment is written once here and emitted (`add`); the buffer is the card's.
import type { CardArtifact, CardFeedbackItem } from "../../utils/cards";
const { shortTime } = useFormat();
const { t } = useI18n();
const props = defineProps<{ name: string; sent?: readonly CardArtifact["comments"][number][]; queued?: readonly Pick<CardFeedbackItem, "text" | "files">[]; seed?: string }>();
const emit = defineEmits<{ add: [text: string, files: File[]] }>();
const open = ref(false);
const draft = ref("");
const attached = ref<File[]>([]);
function show() {
  draft.value = props.seed ?? "";
  open.value = true;
}
function add() {
  const text = draft.value.trim();
  if (!text) return;
  emit("add", text, attached.value);
  draft.value = "";
  attached.value = [];
  open.value = false;
}
</script>

<template>
  <div class="card-whole" data-test="whole-comment">
    <article v-for="(c, j) in sent ?? []" :key="`s${j}`" class="card-note" data-test="whole-sent">
      <header class="card-note__head"><span class="card-note__state"><UIcon name="i-lucide-check" class="icon-s" />{{ t("card.diff.sent", { who: c.actor_name, at: shortTime(c.at) }) }}</span><span class="card-note__span">{{ t("card.feedback.whole") }}</span></header>
      <p class="card-note__text">{{ c.text }}</p>
    </article>
    <article v-for="(c, j) in queued ?? []" :key="`q${j}`" class="card-note" data-queued data-test="whole-queued">
      <header class="card-note__head"><span class="card-note__state"><UIcon name="i-lucide-clock" class="icon-s" />{{ t("card.diff.queued") }}</span><span class="card-note__span">{{ t("card.feedback.whole") }}</span></header>
      <p class="card-note__text">{{ c.text }}</p>
    </article>
    <UButton v-if="!open" type="button" size="sm" color="neutral" variant="outline" icon="i-lucide-message-square-plus" :label="t('card.whole.open')" data-test="whole-open" @click="show" />
    <form v-else class="card-composer card-note" data-composing data-test="whole-composer" @submit.prevent="add">
      <BaseComposer v-model="draft" v-model:files="attached" surface="capture" mode="form" :aria-label="t('card.whole.label', { name })" :placeholder="t('card.whole.placeholder')" autofocus @keydown.esc="open = false" @submit="add" />
      <div class="card-composer__row">
        <UButton type="submit" size="sm" icon="i-lucide-list-plus" :label="t('card.diff.enqueue')" :disabled="!draft.trim()" data-test="whole-queue" />
        <UButton type="button" size="sm" color="neutral" variant="ghost" :label="t('card.cancel')" @click="open = false" />
      </div>
    </form>
  </div>
</template>
