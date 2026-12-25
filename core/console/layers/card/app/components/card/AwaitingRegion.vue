<script setup lang="ts">
// Region (ADR 0104 D3): how many cards await the Director on this one's board, and the way to the next (useCardAwaiting), at the right of the title. The page does not wait for it (card 596).
const props = defineProps<{ card: string }>();
const { count, next } = useCardAwaiting(computed(() => props.card));
</script>

<template>
  <CardAwaiting :count="count" :next="next" />
</template>
