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
    <p v-for="(c, j) in sent ?? []" :key="`s${j}`" class="card-note" data-test="whole-sent"><small>{{ t("card.diff.sent", { who: c.actor_name, at: shortTime(c.at) }) }}</small>{{ c.text }}</p>
    <p v-for="(c, j) in queued ?? []" :key="`q${j}`" class="card-note" data-queued data-test="whole-queued"><small>{{ t("card.diff.queued") }}</small>{{ c.text }}</p>
    <button v-if="!open" type="button" class="card-whole__open" data-test="whole-open" @click="show"><UIcon name="i-lucide-message-square-plus" /> {{ t("card.whole.open") }}</button>
    <form v-else class="card-composer" data-test="whole-composer" @submit.prevent="add">
      <BaseComposer v-model="draft" v-model:files="attached" surface="capture" mode="form" :aria-label="t('card.whole.label', { name })" :placeholder="t('card.whole.placeholder')" autofocus @keydown.esc="open = false" @submit="add" />
      <div class="card-composer__row">
        <button type="submit" class="card-composer__go" :disabled="!draft.trim()" data-test="whole-queue">{{ t("card.diff.enqueue") }}</button>
        <button type="button" @click="open = false">{{ t("card.cancel") }}</button>
        <small>{{ t("card.diff.hint") }}</small>
      </div>
    </form>
  </div>
</template>
