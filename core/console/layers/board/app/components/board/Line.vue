<script setup lang="ts">
// The cards that wait their turn on a board that is full, the next to start first, each a link to its card. The brick numbered them;
// they start, in this order, when a place frees up. Presenter: it takes the cards, it draws them.
import type { BoardPlaced } from "../../utils/boards";

defineProps<{ cards: BoardPlaced[] }>();
</script>

<template>
  <ol v-if="cards.length" class="board-line" data-test="board-line">
    <li v-for="p in cards" :key="p.card.id">
      <span class="num">n° {{ p.activity.turn }}</span>
      <NuxtLink :to="boardCardPath(p.card.board, p.card.id)" class="board-link">{{ p.card.title }}</NuxtLink>
    </li>
  </ol>
  <p v-else class="board-none" data-test="board-line-none">Rien n'attend.</p>
</template>
