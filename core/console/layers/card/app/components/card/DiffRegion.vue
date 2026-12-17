<script setup lang="ts">
// The region of a card's Diff tab (ADR 0104 D3): the files and the diff of the open one, the review's queue and its sending, read through useCardDiff (under `card-diff-<n>`, which
// the frieze's line reads too: one request answers both) and its commands. The page names the card and draws the tab's head; this acts and CardChanges presents.
const props = defineProps<{ card: string }>();
const now = useNow();
const { pull, files, sources, reading, selected, busy, failure, queue, sending, sendFailure, read, select, act, enqueue, send, discard, amend } = useCardDiff(() => props.card);
const { merging, merge } = useCardMerge(() => props.card, async () => { await read(); });
const band = useCardVerdictBand(() => props.card);
const going = computed(() => band.carried.value.pieces + band.carried.value.diff);   // where a verdict awaits, the queue goes with it: the queue leads to the band (card 560)
</script>

<template>
  <CardChanges
    :now="now" :files="files" :sources="sources" :reading="reading" :selected="selected" :busy="busy" :failure="failure" :queue="queue" :sending="sending" :send-failure="sendFailure" :merging="merging"
    @reread="read" @select="select" @act="act" @comment="enqueue" @send="send" @discard="discard" @amend="amend" @merge="merge"
  >
    <template #publish><CardPublishRegion :key="pull()" :card="card" :pull="pull()" /></template>
    <template v-if="band.waits.value && going" #finish><CardVerdictLink :count="going" @go="band.go" /></template>
  </CardChanges>
</template>
