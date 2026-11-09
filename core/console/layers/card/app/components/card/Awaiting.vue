<script setup lang="ts">
// The header's way to the other cards that await the Director: how many, and a link to the one that has waited longest. Nothing when
// none waits.
import type { CardAwaiting } from "../../utils/cards";

defineProps<{ others: CardAwaiting[] }>();
</script>

<template>
  <NuxtLink v-if="others.length" :to="cardPath(others[0]!.card)" class="card-awaiting" :title="others[0]!.card.title" data-test="card-awaiting">
    <BasePill tone="warn">À vous : {{ others.length }} · suivante →</BasePill>
  </NuxtLink>
</template>
