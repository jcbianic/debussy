<script setup lang="ts">
// A board's tools, the header's second level: on the left the state of the board (its capacity, its presets), on the right the tools of the view
// (the agent whose cards are shown, a chip with its cross; the search among its cards, or among the branches of its clone; folding the cards; cutting them into lanes by lot, `byLot`: absent on a post's board, which has no lots, card 597; the choice between its views, which the page lists in `tabs`). A board whose definition does not read has no
// state and no search, only its views. Presenter: it emits what is asked; the page does it.
import type { BoardPreset, BoardTurns } from "../../utils/boards";
import type { BoardRecruit } from "../../utils/boardTeam";
import type { BoardTab } from "../../utils/boardAddress";

withDefaults(defineProps<{
  turns: BoardTurns; awaiting: number[]; presets: BoardPreset[]; preset: string; modified: boolean; busy: boolean;
  tab: BoardTab; tabs: { id: BoardTab; label: string; hint: string }[]; dense: boolean; problem: boolean; byLot?: boolean;
  agent?: Pick<BoardRecruit, "agent" | "agent_name" | "has_face" | "cards">;
}>(), { byLot: undefined, agent: undefined });   // absent is not false: a boolean prop with no default would be
defineEmits<{ set: [value: number]; pause: [paused: boolean]; apply: [id: string]; tab: [tab: BoardTab]; fold: []; clear: []; byLot: [] }>();
const search = defineModel<string>("search", { required: true });
const { t } = useI18n();
</script>

<template>
  <div class="board-tools" role="toolbar" :aria-label="t('board.tools.label')" data-test="board-tools">
    <div class="board-tools__state" role="group" :aria-label="t('board.tools.state')">
      <template v-if="!problem">
        <BoardCapacity :turns="turns" :awaiting="awaiting" :busy="busy" @set="$emit('set', $event)" @pause="$emit('pause', $event)" />
        <BoardPresets :presets="presets" :current="preset" :modified="modified" :busy="busy" @apply="$emit('apply', $event)" />
      </template>
    </div>
    <div class="board-tools__view" role="group" :aria-label="t('board.tools.view')">
      <span v-if="!problem && tab === 'cards' && agent" class="board-tools__agent" data-test="board-agent-chip">
        <BasePersonaFace :persona="{ id: agent.agent, name: agent.agent_name, has_face: agent.has_face }" />
        <span>{{ t('board.tools.agentCards', { name: agent.agent_name }) }} · <span class="num">{{ agent.cards }}</span></span>
        <button type="button" class="board-tools__agent-clear" :aria-label="t('board.tools.clearAgent', { name: agent.agent_name })" :title="t('board.tools.clear')" data-test="board-agent-clear" @click="$emit('clear')"><UIcon name="i-lucide-x" class="icon-s" /></button>
      </span>
      <BaseSearch v-if="!problem && tab !== 'journal'" v-model="search" :label="t('board.tools.search')" :placeholder="tab === 'clone' ? t('board.tools.clonePlaceholder') : t('board.tools.placeholder')" data-test="board-search" />
      <UButton v-if="!problem && tab === 'cards'" :icon="dense ? 'i-lucide-unfold-vertical' : 'i-lucide-fold-vertical'" :aria-label="dense ? t('board.tools.unfold') : t('board.tools.fold')" :title="dense ? t('board.tools.unfold') : t('board.tools.fold')" color="neutral" variant="outline" data-test="board-dense" @click="$emit('fold')" />
      <UButton v-if="!problem && tab === 'cards' && byLot !== undefined" icon="i-lucide-rows-3" :aria-label="t('board.tools.byLot')" :title="t('board.tools.byLotHint')" :aria-pressed="byLot" :color="byLot ? 'primary' : 'neutral'" variant="outline" data-test="board-by-lot" @click="$emit('byLot')">{{ t('board.tools.byLot') }}</UButton>
      <BaseSegmented :model-value="tab" :options="tabs" :label="t('board.tools.tab')" data-test="board-tab" @update:model-value="$emit('tab', $event)" />
    </div>
  </div>
</template>
