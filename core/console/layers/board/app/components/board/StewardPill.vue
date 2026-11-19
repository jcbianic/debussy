<script setup lang="ts">
// A board's steward in its page's header, next to its views: a crown and the word « Steward », or its persona's face and name when an agent plays it, its session's status and what waits for
// it, how many of its conversations wait, or that the first message will make it born. A click asks to open the conversation with it (the page opens its panel). A presenter.
import type { BoardSteward, BoardView } from "../../utils/boards";

import type { Persona } from "~/utils/persona";

defineProps<{ board: BoardView; steward: BoardSteward | null; persona?: Persona | null; waiting: number }>();
defineEmits<{ open: [] }>();
</script>

<template>
  <button type="button" class="steward-pill" data-test="board-steward-pill" :title="boardStewardText(board, steward)" :aria-label="boardStewardText(board, steward)" @click="$emit('open')">
    <UIcon name="i-lucide-crown" class="icon-s steward-pill__crown" />
    <BasePersonaFace v-if="persona" :persona="persona" small />
    <span v-if="persona" class="steward-pill__label steward-pill__name" data-test="board-steward-name">{{ persona.name }}</span>
    <span v-else class="steward-pill__label">Steward</span>
    <SessionStatus v-if="steward" :status="steward.status" :pending="steward.pending" />
    <small v-else class="steward-pill__none">à démarrer</small>
    <small v-if="waiting > 0" class="steward-pill__waiting num" data-test="board-steward-waiting">{{ waiting }} {{ waiting > 1 ? "attendent" : "attend" }}</small>
  </button>
</template>
