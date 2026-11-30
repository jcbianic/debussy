<script setup lang="ts">
// A comment on an artifact as a whole (an image, a video, a prototype's rendering, a link), as a code review draws a comment: the threads already
// sent, then those that wait in the card's buffer, « En attente », edited and deleted in place (`amend`, `discard`, by their place in the buffer,
// `index`), then « Commenter l'ensemble », which opens the field (arriving with `seed`, a video's playing time). The comment is emitted (`add`);
// the buffer is the card's.
import type { CardArtifact } from "../../utils/cards";
import type { CardFeedbackItem } from "../../utils/cardFeedback";
import type { Voice } from "~/utils/persona";
const { shortTime } = useFormat();
const { t } = useI18n();
const props = defineProps<{ name: string; who?: Voice; sent?: readonly CardArtifact["comments"][number][]; queued?: readonly (Pick<CardFeedbackItem, "text" | "attached"> & { index: number })[]; seed?: string; opened?: boolean }>();
const emit = defineEmits<{ add: [text: string, files: File[]]; amend: [index: number, text: string, files?: File[]]; discard: [index: number] }>();
const open = ref(!!props.opened);   // `opened`: it arrives with its field open, as a quotation asks (card 182)
function add(text: string, files: File[]) {
  emit("add", text, files);
  open.value = false;
}
</script>

<template>
  <div class="card-whole" data-test="whole-comment">
    <CardReviewNote v-for="(c, j) in sent ?? []" :key="`s${j}`" :who="{ name: c.actor_name, face: null }" :text="c.text" :at="shortTime(c.at)" :span="t('card.feedback.whole')" data-test="whole-sent" />
    <CardReviewNote
      v-for="c in queued ?? []" :key="`q${c.index}`" :who="who ?? directorVoice(null)" :text="c.text" pending :span="t('card.feedback.whole')" :files="c.attached" data-test="whole-queued"
      @amend="(text, files) => emit('amend', c.index, text, files)" @discard="emit('discard', c.index)"
    />
    <UButton v-if="!open" type="button" size="sm" color="neutral" variant="outline" icon="i-lucide-message-square-plus" :label="t('card.whole.open')" data-test="whole-open" @click="open = true" />
    <CardReviewForm
      v-else :head="t('card.whole.open')" :label="t('card.whole.label', { name })" :placeholder="t('card.whole.placeholder')" :seed="props.seed" surface="capture"
      data-test="whole-composer" @add="add" @cancel="open = false"
    />
  </div>
</template>
