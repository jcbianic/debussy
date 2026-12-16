<script setup lang="ts">
// The region of a card's walkthrough, in the tab of its type (ADR 0104 D3): the walk of the version `n` of `type`, read from the card (`card-<n>`) with its anchors cut from the
// diff the Diff tab reads (`card-diff-<n>`: one request serves both), through useCardWalkthrough and its `←` and `→`; the comments on its lines wait in the card's review queue, which it sends from the bar. The page names the card and the version; this acts and CardWalkthrough presents.
const props = defineProps<{ card: string; type: string; n: number }>();
const { walk, title, at, file, flash, go, goFile, unfolded, toggle, opened, unfold, mark, marking, failure, busy, queue, enqueue, amend, discard, send, sending, sendFailure } = useCardWalkthrough(() => props.card, () => props.type, () => props.n);
</script>

<template>
  <CardWalkthrough :walk="walk" :title="title" :at="at" :file="file" :flash="flash" :unfolded="unfolded" :opened="opened" :busy="busy || marking" :failure="failure || sendFailure" :queue="queue" :sending="sending" @comment="enqueue" @amend="amend" @discard="discard" @send="send" @mark="mark" @toggle="toggle" @go="go" @file="goFile" @unfold="unfold"><template #publish><CardPublishRegion :card="card" /></template></CardWalkthrough>
</template>
