<script setup lang="ts">
// What holds a board steward's conversation: a panel over the page (USlideover) or, `docked`, a column of the page beside its content, with no veil, so that what the page draws stays within reach.
// Both give the content a way to close it. Presenter.
defineProps<{ title: string; docked: boolean }>();
const open = defineModel<boolean>("open", { required: true });
</script>

<template>
  <aside v-if="docked && open" class="board-talk board-talk--docked" :aria-label="title" data-test="board-talk-docked">
    <slot :close="() => (open = false)" />
  </aside>
  <USlideover v-else-if="!docked" v-model:open="open" :title="title" :ui="{ content: 'board-talk' }">
    <template #content="{ close }"><slot :close="close" /></template>
  </USlideover>
</template>
