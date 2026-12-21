<script setup lang="ts">
// Region (ADR 0104 D3): reads through useCardContract (the page's own read of the card, no request more); a card with no contract draws nothing.
const props = defineProps<{ card: string }>();
const { contract } = useCardContract(toRef(props, "card"));
</script>

<template>
  <CardContract v-if="contract" :contract="contract" :card="card" />
</template>
