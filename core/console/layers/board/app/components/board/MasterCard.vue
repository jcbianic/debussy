<script setup lang="ts">
// A board's master in the app's header, from any page: the board's mark, the word « Master » (the board's name when the instance has
// several), its session's status and what waits for it, or that the first message will make it born. A click asks to open the
// conversation with it (the layout opens its panel). A presenter.
import type { BoardMasters, BoardView } from "../../utils/boards";

defineProps<{ board: BoardView; master: BoardMasters[string] | null; label: string }>();
defineEmits<{ open: [] }>();
</script>

<template>
  <button type="button" class="master-card" :data-test="`board-master-${board.id}`" :title="boardMasterText(board, master)" :aria-label="boardMasterText(board, master)"
          @click="$emit('open')">
    <BaseMark :icon="boardIcon(board)" :tint="board.color" />
    <span class="master-card__label">{{ label }}</span>
    <UIcon name="i-lucide-crown" class="icon-s master-card__crown" />
    <SessionStatus v-if="master" :status="master.status" :pending="master.pending" />
    <small v-else class="master-card__none">à démarrer</small>
  </button>
</template>
