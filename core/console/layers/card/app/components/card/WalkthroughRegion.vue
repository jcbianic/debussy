<script setup lang="ts">
// The region of a card's walkthrough, in the tab of its type (ADR 0104 D3): the steps of the version `n` of `type`, read from the card (`card-<n>`) with their anchors cut from the
// diff the Diff tab reads (`card-diff-<n>`: one request serves both), through useCardWalkthrough and its `←` and `→`. The page names the card and the version; this acts and CardWalkthrough presents.
const props = defineProps<{ card: string; type: string; n: number }>();
const { steps, at, go, unfolded, toggle, commit, busy } = useCardWalkthrough(() => props.card, () => props.type, () => props.n);
</script>

<template>
  <CardWalkthrough :steps="steps" :at="at" :unfolded="unfolded" :commit="commit" :busy="busy" @go="go" @toggle="toggle" />
</template>
