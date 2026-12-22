<script setup lang="ts">
import type { BoardAwaitingTally } from "../../utils/boardWaiting";

const props = defineProps<{ tally: BoardAwaitingTally | null; first?: { id: number; board: string; title: string } }>();
const emit = defineEmits<{ open: [card: number] }>();
const tongue = useTongue();
const text = computed(() => boardAwaitingText(props.tally, tongue.value));
</script>

<template>
  <template v-if="text">
    <button v-if="first" type="button" class="board-to-decide" :title="first.title" data-test="board-to-decide" @click="emit('open', first.id)"><BasePill tone="warn">{{ text }}</BasePill></button>
    <BasePill v-else tone="warn" class="board-to-decide" data-test="board-to-decide">{{ text }}</BasePill>
  </template>
</template>
