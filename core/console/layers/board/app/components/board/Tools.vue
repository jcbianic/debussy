<script setup lang="ts">
// A board's tools, the header's second level: on the left the state of the board (its capacity, its presets), on the right the tools of the view
// (the search among its cards, folding them, the choice between the cards and the journal). A board whose definition does not read has no
// state and no search, only its views. Presenter: it emits what is asked; the page does it.
import type { BoardPreset, BoardTab, BoardTurns } from "../../utils/boards";

defineProps<{
  turns: BoardTurns; awaiting: number[]; presets: BoardPreset[]; preset: string; modified: boolean; busy: boolean;
  tab: BoardTab; dense: boolean; problem: boolean;
}>();
defineEmits<{ set: [value: number]; pause: [paused: boolean]; apply: [id: string]; tab: [tab: BoardTab]; fold: [] }>();
const search = defineModel<string>("search", { required: true });
const { t } = useI18n();
const tongue = useTongue();
const tabs = computed(() => boardTabs(tongue.value));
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
      <BaseSearch v-if="!problem && tab === 'cards'" v-model="search" :label="t('board.tools.search')" :placeholder="t('board.tools.placeholder')" data-test="board-search" />
      <UButton v-if="!problem && tab === 'cards'" :icon="dense ? 'i-lucide-unfold-vertical' : 'i-lucide-fold-vertical'" :aria-label="dense ? t('board.tools.unfold') : t('board.tools.fold')" :title="dense ? t('board.tools.unfold') : t('board.tools.fold')" color="neutral" variant="outline" data-test="board-dense" @click="$emit('fold')" />
      <BaseSegmented :model-value="tab" :options="tabs" :label="t('board.tools.tab')" data-test="board-tab" @update:model-value="$emit('tab', $event)" />
    </div>
  </div>
</template>
