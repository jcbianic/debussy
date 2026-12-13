<script setup lang="ts">
// A board's Board Steward at the head of its page's header, first of its team: its persona's crowned face and name (a crown and the word « Steward »
// when no agent plays it), its state in the two words the board always uses (au travail, silencieux: none while the board cannot say), how many of its
// conversations are open and how many are for the Director (icon and figure, each left out at 0; the words are in the tooltip), or that the first message will make it born. Its post's name, « Board Steward », is in the tooltip. A click asks to open the
// conversation with it (the page opens its panel). Compact or narrow, CSS keeps its face and the « à vous » figure as a badge on it. A presenter.
import type { BoardPresence, BoardSteward } from "../../utils/boardTeam";
import type { BoardView } from "../../utils/boards";

import type { Persona } from "~/utils/persona";

const props = defineProps<{ board: BoardView; steward: BoardSteward | null; persona?: Persona | null; tally: { open: number; yours: number }; presence?: BoardPresence }>();
defineEmits<{ open: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const text = computed(() => [boardStewardText(props.board, props.steward, props.presence, tongue.value),
  ...(props.tally.open > 0 ? [t("board.stewards.openTalks", props.tally.open)] : []), ...(props.tally.yours > 0 ? [t("board.stewards.yoursTalks", props.tally.yours)] : [])].join(" · "));
</script>

<template>
  <button type="button" class="steward-pill" :data-presence="presence" data-test="board-steward-pill" :title="text" :aria-label="text" aria-keyshortcuts="s" @click="$emit('open')">
    <span v-if="persona" class="steward-pill__face"><BasePersonaFace :persona="persona" size="m" /><UIcon name="i-lucide-crown" class="icon-s steward-pill__crown" /></span>
    <UIcon v-else name="i-lucide-crown" class="icon-s steward-pill__crown" />
    <span class="steward-pill__text">
      <span v-if="persona" class="steward-pill__label steward-pill__name" data-test="board-steward-name">{{ persona.name }}</span>
      <BaseRole v-if="persona" :title="persona.title" :description="persona.description" />
      <span v-else class="steward-pill__label">{{ t('board.stewards.steward') }}</span>
      <small v-if="!steward" class="steward-pill__none">{{ t('board.stewards.toStart') }}</small>
      <small v-else-if="presence" class="steward-pill__state" data-test="board-steward-presence">{{ boardPresenceText(presence, tongue) }}</small>
    </span>
    <BoardTalkCount v-if="tally.open > 0" kind="open" :n="tally.open" data-test="board-steward-open" />
    <BoardTalkCount v-if="tally.yours > 0" kind="yours" :n="tally.yours" data-test="board-steward-yours" />
    <span v-if="tally.yours > 0" class="steward-pill__badge num" aria-hidden="true" data-test="board-steward-badge">{{ tally.yours }}</span>
  </button>
</template>
