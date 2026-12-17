<script setup lang="ts">
// The region of a card's walkthrough, in the tab of its type (ADR 0104 D3): the walk of the version `n` of `type`, read from the card (`card-<n>`) with its anchors cut from the
// diff the Diff tab reads (`card-diff-<n>`: one request serves both), through useCardWalkthrough and its `←` and `→`; the comments on its lines wait in the card's review queue, which it sends from the bar. The page names the card and the version; this acts and CardWalkthrough presents.
const { t } = useI18n();
const props = defineProps<{ card: string; type: string; n: number }>();
const ask = useCardWalkAsk(() => props.card);
const { walk, title, at, file, flash, go, goFile, unfolded, toggle, opened, unfold, mark, marking, failure, busy, queue, enqueue, amend, discard, send, sending, sendFailure } = useCardWalkthrough(() => props.card, () => props.type, () => props.n);
const band = useCardVerdictBand(() => props.card);
const going = computed(() => band.carried.value.pieces + band.carried.value.diff);   // where a verdict awaits, the queue goes with it: the bar leads to the band (card 560)
</script>

<template>
  <CardWalkthrough :walk="walk" :title="title" :at="at" :file="file" :flash="flash" :unfolded="unfolded" :opened="opened" :busy="busy || marking" :failure="failure || sendFailure" :queue="queue" :sending="sending" @comment="enqueue" @amend="amend" @discard="discard" @send="send" @mark="mark" @toggle="toggle" @go="go" @file="goFile" @unfold="unfold"><template #publish><CardPublishRegion :card="card" /></template>
    <template v-if="band.waits.value && going" #finish><CardVerdictLink :count="going" @go="band.go" /></template>
    <template #ask="{ on, at: k, of, title: stepTitle, path, line, end, side, text, done }">
      <div v-if="on === 'lines'" class="card-walk__ask-line" @vue:unmounted="ask.forget()">
        <UButton type="button" size="sm" color="neutral" variant="outline" icon="i-lucide-message-circle-question-mark" :label="t('card.walkthrough.ask.line')" :disabled="ask.busy.value" data-test="walk-ask-line" @click="ask.ask({ at: k, of, title: stepTitle, on: 'lines', path, line, end, side }, text).then((ok) => ok && done())" />
        <BaseNotice v-if="ask.refusal({ at: k, of, title: stepTitle, on: 'lines', path, line, end, side })" tone="bad" icon="i-lucide-circle-alert" data-test="walk-ask-line-failure">{{ ask.refusal({ at: k, of, title: stepTitle, on: 'lines', path, line, end, side }) }}</BaseNotice>
      </div>
      <button v-else-if="on === 'why'" type="button" class="card-walk__ask card-walk__ask--why" :aria-label="t('card.walkthrough.ask.openWhy')" :title="t('card.walkthrough.ask.openWhy')" data-test="walk-ask-why" @click="ask.open({ at: k, of, title: stepTitle, on: 'why' })"><UIcon name="i-lucide-message-circle-question-mark" aria-hidden="true" /></button>
      <button v-else type="button" class="card-walk__seen card-walk__ask" data-test="walk-ask" @click="ask.open({ at: k, of, title: stepTitle, on: 'step' })"><UIcon name="i-lucide-message-circle-question-mark" aria-hidden="true" /> {{ t("card.walkthrough.ask.open") }}</button>
    </template>
  </CardWalkthrough>
  <CardWalkAsk :open="ask.opened.value" :card="card" :agents="ask.agents.value" :agent="ask.agent.value" :kept="ask.kept.value" :session="ask.session.value" :prefill="ask.prefill.value" :send="ask.send" @update:open="(v) => { if (!v) ask.close(); }" @choose="ask.choose" />
</template>
