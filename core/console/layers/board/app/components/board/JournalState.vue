<script setup lang="ts">
// Which lines of a board's journal to show: all of its cards' lines, or those written while a card was at one of its states. The
// choice is the caller's; the gateway reads it.
defineProps<{ states: readonly { id: string; label: string }[] }>();
const state = defineModel<string>({ required: true });
const { t } = useI18n();
</script>

<template>
  <select v-model="state" class="board-journal-state" :aria-label="t('board.journalState.label')" data-test="board-journal-state">
    <option value="">{{ t('board.journalState.all') }}</option>
    <option v-for="s in states" :key="s.id" :value="s.id">{{ s.label }}</option>
  </select>
</template>
