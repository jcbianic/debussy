<script setup lang="ts">
// A board's capacity, how many of its cards work at once, on the board itself: a pill with a square per place (a card at work, ringed
// when it awaits the Director; a free place, empty) and what waits, and beside it a minus and a plus that set it one card at a time (0:
// no limit). Presenter: it emits the value asked; the page sets it (useBoard).
import type { BoardTurns } from "../../utils/boards";

const props = defineProps<{ turns: BoardTurns; awaiting: number[]; busy: boolean }>();
defineEmits<{ set: [value: number] }>();
const free = computed(() => Math.max(0, props.turns.capacity - props.turns.active.length));
</script>

<template>
  <span class="board-capacity" data-test="board-capacity">
    <UButton icon="i-lucide-minus" color="neutral" variant="outline" size="xs" aria-label="Une carte de moins (0 : aucune limite)" :disabled="busy || turns.capacity <= 0" data-test="board-capacity-less" @click="$emit('set', turns.capacity - 1)" />
    <span class="board-capacity__pill" role="group" aria-label="Capacité du board">
      <span class="board-capacity__slots" role="list" aria-label="Places du board">
        <span v-for="id in turns.active" :key="id" class="board-capacity__slot" role="listitem" :data-awaits="awaiting.includes(id) || undefined" :aria-label="`Carte ${id}`" data-test="board-capacity-slot" />
        <span v-for="n in free" :key="`free-${n}`" class="board-capacity__slot" role="listitem" data-free aria-label="Place libre" data-test="board-capacity-free" />
      </span>
      <span class="num" data-test="board-capacity-text">{{ boardCapacityText(turns) }}</span>
    </span>
    <UButton icon="i-lucide-plus" color="neutral" variant="outline" size="xs" aria-label="Une carte de plus" :disabled="busy" data-test="board-capacity-more" @click="$emit('set', turns.capacity + 1)" />
  </span>
</template>
