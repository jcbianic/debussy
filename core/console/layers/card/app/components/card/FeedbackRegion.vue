<script setup lang="ts">
// Region (ADR 0104 D3): the one way out of the review buffer; it reads the card under the page's own key and sends alone (useCardFeedback). The presenters around it leave it a slot and know nothing of the send.
// Where a decision awaits (the band waits, useCardVerdictBand) the review has no send of its own: its comments go with the verdict (`band.leads`), and each of these places leads to the band (CardVerdictLink).
const props = withDefaults(defineProps<{ card: string; shape?: "button" | "block" | "seen"; always?: boolean }>(), { shape: "button", always: false });
const { t } = useI18n();
const feedback = useCardFeedback(() => props.card);
const band = useCardVerdictBand(() => props.card);
</script>

<template>
  <template v-if="shape === 'seen'">
    <template v-if="feedback.count.value">
      <CardVerdictLink v-if="band.leads.value" :count="band.carried.value.going" @go="band.go" />
      <template v-else>
        <CardSeenSend :count="feedback.sendable.value" :to="feedback.to.value" :busy="feedback.sending.value" :failure="feedback.sendFailure.value" @send="feedback.send" />
        <BaseNotice v-if="feedback.sendFailure.value" tone="bad" icon="i-lucide-circle-alert">{{ feedback.sendFailure.value }}</BaseNotice>
      </template>
    </template>
    <p v-else class="card-seen__lead">{{ t("card.captures.seenNothing") }}</p>
  </template>
  <CardVerdictLink v-else-if="band.leads.value" :count="band.carried.value.going" :block="shape === 'block'" @go="band.go" />
  <CardReviewFinish v-else-if="always || feedback.count.value" :count="feedback.sendable.value" :to="feedback.to.value" :reads="feedback.reading.value" :sending="feedback.sending.value" :failure="feedback.sendFailure.value" :block="shape === 'block'" @send="feedback.send" />
</template>
