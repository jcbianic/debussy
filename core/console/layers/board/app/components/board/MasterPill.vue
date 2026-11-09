<script setup lang="ts">
// A board's master in its page's header, next to its views: the word « Master » with a crown, its session's status and what waits for
// it, or that the first message will make it born. A click asks to open the conversation with it (the page opens its panel). A presenter.
import type { BoardMaster, BoardView } from "../../utils/boards";

defineProps<{ board: BoardView; master: BoardMaster | null }>();
defineEmits<{ open: [] }>();
</script>

<template>
  <button type="button" class="master-pill" data-test="board-master-pill" :title="boardMasterText(board, master)" :aria-label="boardMasterText(board, master)" @click="$emit('open')">
    <UIcon name="i-lucide-crown" class="icon-s master-pill__crown" />
    <span class="master-pill__label">Master</span>
    <SessionStatus v-if="master" :status="master.status" :pending="master.pending" />
    <small v-else class="master-pill__none">à démarrer</small>
  </button>
</template>
