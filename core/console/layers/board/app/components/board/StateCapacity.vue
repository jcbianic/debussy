<script setup lang="ts">
// The capacity of each state of a board, how many cards may be at it at once (the others wait there, in line, in the order they came):
// a row per state with what it holds, and a minus and a plus that set it one card at a time (0: no limit). Presenter: it emits the
// state and the value asked; the page sets it (useBoard).
import type { BoardStateLine } from "../../utils/boards";

defineProps<{ states: { id: string; label: string }[]; lines: Record<string, BoardStateLine>; busy: boolean }>();
defineEmits<{ set: [state: string, value: number] }>();
</script>

<template>
  <ul class="board-state-capacity" data-test="board-state-capacity">
    <li v-for="s in states" :key="s.id" class="board-state-capacity__row" :data-test="`board-state-capacity-${s.id}`">
      <span class="board-state-capacity__label">{{ s.label }}</span>
      <span class="board-state-capacity__text num" data-test="board-state-capacity-text">{{ boardStateLineText(lines[s.id]) }}</span>
      <UButton icon="i-lucide-minus" color="neutral" variant="outline" size="xs" :aria-label="`Une carte de moins à ${s.label} (0 : aucune limite)`" :disabled="busy || !lines[s.id]?.capacity" data-test="board-state-capacity-less" @click="$emit('set', s.id, (lines[s.id]?.capacity ?? 0) - 1)" />
      <UButton icon="i-lucide-plus" color="neutral" variant="outline" size="xs" :aria-label="`Une carte de plus à ${s.label}`" :disabled="busy" data-test="board-state-capacity-more" @click="$emit('set', s.id, (lines[s.id]?.capacity ?? 0) + 1)" />
    </li>
  </ul>
</template>
