<script setup lang="ts">
// The header's way to what awaits the Director on the card's board: how many (the brick's figure for the board, the sidebar's and the board's, the
// open card among it when it waits), and a link to the other card that has waited longest. Nothing when none waits.
import type { CardAwaiting } from "../../utils/cards";

defineProps<{ count: number; next?: CardAwaiting }>();
</script>

<template>
  <NuxtLink v-if="count && next" :to="cardPath(next.card)" class="card-awaiting" :title="next.card.title" data-test="card-awaiting">
    <BasePill tone="warn">À vous : {{ count }} · suivante →</BasePill>
  </NuxtLink>
  <BasePill v-else-if="count" tone="warn" class="card-awaiting" data-test="card-awaiting">À vous : {{ count }}</BasePill>
</template>
