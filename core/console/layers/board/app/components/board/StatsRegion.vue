<script setup lang="ts">
const props = defineProps<{ board: string }>();
const emit = defineEmits<{ asked: [read: Promise<unknown>] }>();   // the read it began, for what the page asks for last (useBoard's `whole`)
const { stats, ready } = useBoardStats(() => props.board);
emit("asked", ready);
</script>

<template>
  <BoardStatsFacts :stats="stats" />
  <p v-if="stats" class="board-fold-foot"><NuxtLink :to="`/boards/${board}/stats`" data-test="board-stats-stays">{{ $t('board.stays.link') }}</NuxtLink></p>
</template>
