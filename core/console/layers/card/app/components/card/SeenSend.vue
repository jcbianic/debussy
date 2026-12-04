<script setup lang="ts">
// The send of « Tout vu »: the summary field and « Envoyer la revue (n) », which go through the same `send(summary)` as « Terminer la revue ». It was the foot of
// CaptureSeen; CardFeedbackRegion draws it, with the buffer's count, whom it is for, and the state of the send. Presenter.
const { t } = useI18n();
const props = defineProps<{ count: number; to: string; busy: boolean; failure: string; back?: string; decision?: string; stale?: object | null }>();
const emit = defineEmits<{ send: [summary: string, back: boolean] }>();
const summary = ref("");
function send(back = !!props.back) { emit("send", summary.value.trim(), back); }
watch(() => props.busy, (now, was) => { if (was && !now && !props.failure && !props.stale) summary.value = ""; });
</script>

<template>
  <form class="card-seen__send" :aria-label="t('card.review.finishTitle')" data-test="card-seen-form" @submit.prevent="send()">
    <BaseComposer v-model="summary" surface="capture" mode="form" :aria-label="t('card.review.summary')" :placeholder="t('card.review.summaryPlaceholder')" data-test="card-seen-summary" @submit="send()" />
    <p v-if="back" class="card-seen__back" data-test="card-seen-back">{{ t("card.review.back", { decision: decision || "", option: back }) }}</p>
    <div class="card-seen__foot">
      <span>{{ to ? t("card.review.lead", { n: count, to }, count) : t("card.review.leadNobody", { n: count }, count) }}</span>
      <span v-if="back" class="card-seen__acts">
        <UButton type="button" color="neutral" variant="ghost" :disabled="busy" :label="t('card.review.sendOnly')" data-test="card-seen-send" @click="send(false)" />
        <UButton type="submit" color="success" icon="i-lucide-check" :loading="busy" :disabled="busy" :label="busy ? t('card.queue.sending') : t('card.review.sendBack', { option: cardFeedbackBackLabel(back) })" data-test="card-buffer-send-back" />
      </span>
      <UButton v-else type="submit" color="success" icon="i-lucide-check" :loading="busy" :disabled="busy" data-test="card-seen-send">{{ busy ? t("card.queue.sending") : t("card.review.send") }} <span class="num">{{ count }}</span></UButton>
    </div>
  </form>
</template>
