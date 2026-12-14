<script setup lang="ts">
// The region of a card's walkthrough, in the tab of its type (ADR 0104 D3): the walk of the version `n` of `type`, read from the card (`card-<n>`) with its anchors cut from the
// diff the Diff tab reads (`card-diff-<n>`: one request serves both), through useCardWalkthrough and its `←` and `→`. The page names the card and the version; this acts and CardWalkthrough presents.
const props = defineProps<{ card: string; type: string; n: number }>();
const { walk, title, at, file, flash, go, goFile, unfolded, toggle, opened, unfold, mark, failure, busy } = useCardWalkthrough(() => props.card, () => props.type, () => props.n);
</script>

<template>
  <CardWalkthrough :walk="walk" :title="title" :at="at" :file="file" :flash="flash" :unfolded="unfolded" :opened="opened" :busy="busy" :failure="failure" @mark="mark" @toggle="toggle" @go="go" @file="goFile" @unfold="unfold" />
</template>
