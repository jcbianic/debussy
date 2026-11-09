<script setup lang="ts">
// Which lines of a board's journal to show: all of its cards' lines, or those written while a card was at one of its states. The
// choice is the caller's; the gateway reads it.
defineProps<{ states: readonly { id: string; label: string }[] }>();
const state = defineModel<string>({ required: true });
</script>

<template>
  <select v-model="state" class="board-journal-state" aria-label="État du journal" data-test="board-journal-state">
    <option value="">Tout le board</option>
    <option v-for="s in states" :key="s.id" :value="s.id">{{ s.label }}</option>
  </select>
</template>
