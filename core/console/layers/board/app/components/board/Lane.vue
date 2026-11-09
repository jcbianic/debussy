<script setup lang="ts">
// Which lines of a board's journal to show: its whole journal (its cards' lines), or a lane's (the lines written while a card was at
// one of its states). The choice is the caller's; the gateway reads it.
defineProps<{ states: readonly { id: string; label: string }[] }>();
const lane = defineModel<string>({ required: true });
</script>

<template>
  <select v-model="lane" class="board-journal-lane" aria-label="Lane du journal" data-test="board-journal-lane">
    <option value="">Tout le board</option>
    <option v-for="s in states" :key="s.id" :value="s.id">{{ s.label }}</option>
  </select>
</template>
