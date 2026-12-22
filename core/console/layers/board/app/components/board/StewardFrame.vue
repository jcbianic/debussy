<script setup lang="ts">
// `docked`: a column beside the content with no veil, so that what the page draws stays within reach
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
