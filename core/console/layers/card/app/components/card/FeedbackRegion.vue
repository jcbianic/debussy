<script setup lang="ts">
// The region of a card's review buffer (ADR 0104 D3): the one way out of it. It reads the card under the page's own key (`card-<n>`), reads the buffer and
// sends alone (useCardFeedback). `shape` says what it draws: « Terminer la revue (n) », a button (`button`, in a header or a bar) or stretched to its column
// (`block`, the rail), drawn once something waits (`always`: where a bar keeps its place, off while nothing waits), or the send of « Tout vu » (`seen`). The presenters around it leave it a slot and know nothing of the send.
const props = withDefaults(defineProps<{ card: string; shape?: "button" | "block" | "seen"; always?: boolean }>(), { shape: "button", always: false });
const { t } = useI18n();
const feedback = useCardFeedback(() => props.card);
const back = computed(() => feedback.back.value?.option.label);
const decision = computed(() => feedback.back.value?.label);
// « Tout vu » draws its form with the way back worked out then (the window of the button does it when it opens).
if (props.shape === "seen") watch(() => feedback.count.value > 0, (waits) => { if (waits) feedback.open(); }, { immediate: true });
</script>

<template>
  <template v-if="shape === 'seen'">
    <template v-if="feedback.count.value">
      <CardSeenSend :count="feedback.sendable.value" :to="feedback.to.value" :busy="feedback.sending.value" :failure="feedback.sendFailure.value" :back="back" :decision="decision" :stale="feedback.stale.value" @send="feedback.send" />
      <CardStale v-if="feedback.stale.value" :stale="feedback.stale.value" @close="feedback.dismissStale" />
      <BaseNotice v-if="feedback.sendFailure.value" tone="bad" icon="i-lucide-circle-alert">{{ feedback.sendFailure.value }}</BaseNotice>
    </template>
    <p v-else class="card-seen__lead">{{ t("card.captures.seenNothing") }}</p>
  </template>
  <CardReviewFinish v-else-if="always || feedback.count.value" :count="feedback.sendable.value" :to="feedback.to.value" :reads="feedback.reading.value" :sending="feedback.sending.value" :failure="feedback.sendFailure.value" :block="shape === 'block'" :back="back" :decision="decision" :stale="feedback.stale.value" @send="feedback.send" @open="feedback.open" @close-stale="feedback.dismissStale" />
</template>
