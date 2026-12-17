<script setup lang="ts">
// The region of a card's review buffer (ADR 0104 D3): the one way out of it. It reads the card under the page's own key (`card-<n>`), reads the buffer and
// sends alone (useCardFeedback). `shape` says what it draws: « Terminer la revue (n) », a button (`button`, in a header or a bar) or stretched to its column
// (`block`, the rail), drawn once something waits (`always`: where a bar keeps its place, off while nothing waits), or the send of « Tout vu » (`seen`). The presenters around it leave it a slot and know nothing of the send.
// Where a decision awaits (the band waits, useCardVerdictBand) the review has no send of its own: its comments go with the verdict, and each of these places leads to the band (CardVerdictLink; card 560).
const props = withDefaults(defineProps<{ card: string; shape?: "button" | "block" | "seen"; always?: boolean }>(), { shape: "button", always: false });
const { t } = useI18n();
const feedback = useCardFeedback(() => props.card);
const band = useCardVerdictBand(() => props.card);
const verdict = computed(() => band.waits.value && band.carried.value.pieces > 0);
const going = computed(() => band.carried.value.pieces + band.carried.value.diff);   // what goes with the verdict, the diff's comments too
</script>

<template>
  <template v-if="shape === 'seen'">
    <template v-if="feedback.count.value">
      <CardVerdictLink v-if="verdict" :count="going" @go="band.go" />
      <template v-else>
        <CardSeenSend :count="feedback.sendable.value" :to="feedback.to.value" :busy="feedback.sending.value" :failure="feedback.sendFailure.value" @send="feedback.send" />
        <BaseNotice v-if="feedback.sendFailure.value" tone="bad" icon="i-lucide-circle-alert">{{ feedback.sendFailure.value }}</BaseNotice>
      </template>
    </template>
    <p v-else class="card-seen__lead">{{ t("card.captures.seenNothing") }}</p>
  </template>
  <CardVerdictLink v-else-if="verdict" :count="going" :block="shape === 'block'" @go="band.go" />
  <CardReviewFinish v-else-if="always || feedback.count.value" :count="feedback.sendable.value" :to="feedback.to.value" :reads="feedback.reading.value" :sending="feedback.sending.value" :failure="feedback.sendFailure.value" :block="shape === 'block'" @send="feedback.send" />
</template>
