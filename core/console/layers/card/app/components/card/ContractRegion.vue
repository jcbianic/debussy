<script setup lang="ts">
// The region of a card's contract (ADR 0104 D3): the matrix of the grid its framing promises, read through useCardContract (the page's own read of the card, no request more).
// A card with no contract draws nothing: its frieze has no Contrat line either.
const props = defineProps<{ card: string }>();
const { contract } = useCardContract(toRef(props, "card"));
</script>

<template>
  <CardContract v-if="contract" :contract="contract" :card="card" />
</template>
