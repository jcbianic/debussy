<script setup lang="ts">
// A board's steward in its page's header, next to its views: a crown and the word « Steward », or its persona's face and name when an agent plays it, its session's status and what waits for
// it, how many of its conversations wait, or that the first message will make it born. A click asks to open the conversation with it (the page opens its panel). A presenter.
import type { BoardSteward, BoardView } from "../../utils/boards";

import type { Persona } from "~/utils/persona";

defineProps<{ board: BoardView; steward: BoardSteward | null; persona?: Persona | null; waiting: number }>();
defineEmits<{ open: [] }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <button type="button" class="steward-pill" data-test="board-steward-pill" :title="boardStewardText(board, steward, tongue)" :aria-label="boardStewardText(board, steward, tongue)" @click="$emit('open')">
    <UIcon name="i-lucide-crown" class="icon-s steward-pill__crown" />
    <BasePersonaFace v-if="persona" :persona="persona" small />
    <span v-if="persona" class="steward-pill__label steward-pill__name" data-test="board-steward-name">{{ persona.name }}</span>
    <span v-else class="steward-pill__label">{{ t('board.stewards.steward') }}</span>
    <SessionStatus v-if="steward" :status="steward.status" :pending="steward.pending" />
    <small v-else class="steward-pill__none">{{ t('board.stewards.toStart') }}</small>
    <small v-if="waiting > 0" class="steward-pill__waiting num" data-test="board-steward-waiting">{{ t('board.stewards.waiting', waiting) }}</small>
  </button>
</template>
