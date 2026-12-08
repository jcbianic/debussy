<script setup lang="ts">
// « Terminer la revue (n) », the one way out of the card's buffer: a green button that counts what waits (`count`, those that will be sent) and
// opens a popover, as a code review does: how many comments go and to whom (`to`), a summary to write if one wants (sent with them, as a
// comment on the first artifact commented, as a whole), and « Envoyer la revue » (`send`). What the gateway refused is said in it, the
// buffer kept; sent, it closes. `reads` lists, under « Ce que <handler> lira », each item's place and the words that really go (one rule with the send). `block` stretches the button to its column (the rail). Presenter.
import type { CardRefusal } from "../../utils/cards";
const { t } = useI18n();
const props = defineProps<{ count: number; to: string; sending?: boolean; failure?: string; block?: boolean; back?: string; decision?: string; stale?: CardRefusal | null; reads?: readonly { anchor: string; text: string }[] }>();
const emit = defineEmits<{ send: [summary: string, back: boolean]; open: []; closeStale: [] }>();
const open = ref(false);
const summary = ref("");
function send(back = !!props.back) { emit("send", summary.value.trim(), back); }
watch(open, (now) => { if (now) emit("open"); });
watch(() => props.sending, (now, was) => { if (was && !now && !props.failure && !props.stale) { open.value = false; summary.value = ""; } });
</script>

<template>
  <UPopover v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <UButton color="success" icon="i-lucide-message-square-check" trailing-icon="i-lucide-chevron-down" :block="block" :disabled="!count" :aria-label="`${t('card.review.finish')} ${count}`" class="card-review-finish" data-test="review-finish">
      <span class="card-review-finish__label">{{ t("card.review.finish") }}</span> <span class="card-review-finish__n num" data-test="review-finish-count">{{ count }}</span>
    </UButton>
    <template #content>
      <form class="card-review-pop" :aria-label="t('card.review.finishTitle')" data-test="review-finish-pop" @submit.prevent="send()">
        <h3 class="card-review-pop__title">{{ t("card.review.finishTitle") }}</h3>
        <p class="card-review-pop__lead">{{ to ? t("card.review.lead", { n: count, to }, count) : t("card.review.leadNobody", { n: count }, count) }}</p>
        <section v-if="reads?.length" class="card-review-pop__reads" data-test="review-finish-reads">
          <h4 class="card-review-pop__reads-title" data-test="review-finish-reads-title">{{ to ? t("card.review.reads", { to }) : t("card.review.readsNobody") }}</h4>
          <ul><li v-for="(r, i) in reads" :key="i" data-test="review-finish-read"><b class="mono">{{ r.anchor }}</b> <span>{{ r.text }}</span></li></ul>
        </section>
        <p v-if="back" class="card-review-pop__back" data-test="review-finish-back">{{ t("card.review.back", { decision: decision || "", option: back }) }}</p>
        <BaseComposer v-model="summary" surface="capture" mode="form" :aria-label="t('card.review.summary')" :placeholder="t('card.review.summaryPlaceholder')" @submit="send()" />
        <CardStale v-if="stale" :stale="stale" @close="emit('closeStale')" />
        <BaseNotice v-if="failure" tone="bad" icon="i-lucide-unplug">{{ failure }}</BaseNotice>
        <div class="card-review-form__foot">
          <span class="card-review-form__acts">
            <UButton v-if="back" type="button" color="neutral" variant="ghost" :disabled="!count || sending" :label="t('card.review.sendOnly')" data-test="card-buffer-send" @click="send(false)" />
            <UButton v-if="back" type="submit" color="success" :loading="sending" :disabled="!count || sending" :label="sending ? t('card.queue.sending') : t('card.review.sendBack', { option: cardFeedbackBackLabel(back) })" data-test="card-buffer-send-back" />
            <UButton v-else type="submit" color="success" :loading="sending" :disabled="!count || sending" :label="sending ? t('card.queue.sending') : t('card.review.send')" data-test="card-buffer-send" />
          </span>
        </div>
      </form>
    </template>
  </UPopover>
</template>
