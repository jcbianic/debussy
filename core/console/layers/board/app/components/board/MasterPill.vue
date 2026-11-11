<script setup lang="ts">
// A board's master in its page's header, next to its views: a crown and the word « Master », or its persona's face and name when an agent plays it, its session's status and what waits for
// it, how many of its conversations wait, or that the first message will make it born. A click asks to open the conversation with it (the page opens its panel). A presenter.
import type { BoardMaster, BoardView } from "../../utils/boards";

import type { Persona } from "~/utils/persona";

defineProps<{ board: BoardView; master: BoardMaster | null; persona?: Persona | null; waiting: number }>();
defineEmits<{ open: [] }>();
</script>

<template>
  <button type="button" class="master-pill" data-test="board-master-pill" :title="boardMasterText(board, master)" :aria-label="boardMasterText(board, master)" @click="$emit('open')">
    <UIcon name="i-lucide-crown" class="icon-s master-pill__crown" />
    <BasePersonaFace v-if="persona" :persona="persona" small />
    <span v-if="persona" class="master-pill__label master-pill__name" data-test="board-master-name">{{ persona.name }}</span>
    <span v-else class="master-pill__label">Master</span>
    <SessionStatus v-if="master" :status="master.status" :pending="master.pending" />
    <small v-else class="master-pill__none">à démarrer</small>
    <small v-if="waiting > 0" class="master-pill__waiting num" data-test="board-master-waiting">{{ waiting }} {{ waiting > 1 ? "attendent" : "attend" }}</small>
  </button>
</template>
