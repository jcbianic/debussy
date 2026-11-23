<script setup lang="ts">
// A board's Board Steward at the head of its page's header, first of its team: its persona's crowned face and name (a crown and the word « Steward »
// when no agent plays it), its state in the two words the board always uses (au travail, silencieux: none while the board cannot say), how many of its
// conversations are open and how many are for the Director (each left out at 0), or that the first message will make it born. Its post's name, « Board Steward », is in the tooltip. A click asks to open the
// conversation with it (the page opens its panel). Compact or narrow, CSS keeps its face alone. A presenter.
import type { BoardPresence, BoardSteward, BoardView } from "../../utils/boards";

import type { Persona } from "~/utils/persona";

const props = defineProps<{ board: BoardView; steward: BoardSteward | null; persona?: Persona | null; tally: { open: number; yours: number }; presence?: BoardPresence }>();
defineEmits<{ open: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const text = computed(() => boardStewardText(props.board, props.steward, props.presence, tongue.value));
</script>

<template>
  <button type="button" class="steward-pill" :data-presence="presence" data-test="board-steward-pill" :title="text" :aria-label="text" aria-keyshortcuts="s" @click="$emit('open')">
    <span v-if="persona" class="steward-pill__face"><BasePersonaFace :persona="persona" /><UIcon name="i-lucide-crown" class="icon-s steward-pill__crown" /></span>
    <UIcon v-else name="i-lucide-crown" class="icon-s steward-pill__crown" />
    <span class="steward-pill__text">
      <span v-if="persona" class="steward-pill__label steward-pill__name" data-test="board-steward-name">{{ persona.name }}</span>
      <span v-else class="steward-pill__label">{{ t('board.stewards.steward') }}</span>
      <small v-if="!steward" class="steward-pill__none">{{ t('board.stewards.toStart') }}</small>
      <small v-else-if="presence" class="steward-pill__state" data-test="board-steward-presence">{{ boardPresenceText(presence, tongue) }}</small>
    </span>
    <small v-if="tally.open > 0" class="steward-pill__count num" data-test="board-steward-open">{{ t('board.stewards.open', tally.open) }}</small>
    <small v-if="tally.yours > 0" class="steward-pill__count steward-pill__count--yours num" data-test="board-steward-yours">{{ t('board.stewards.yours', tally.yours) }}</small>
  </button>
</template>
