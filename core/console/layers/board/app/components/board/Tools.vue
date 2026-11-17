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
</script>

<template>
  <div class="board-tools" role="toolbar" aria-label="Outils du board" data-test="board-tools">
    <div class="board-tools__state" role="group" aria-label="État du board">
      <template v-if="!problem">
        <BoardCapacity :turns="turns" :awaiting="awaiting" :busy="busy" @set="$emit('set', $event)" @pause="$emit('pause', $event)" />
        <BoardPresets :presets="presets" :current="preset" :modified="modified" :busy="busy" @apply="$emit('apply', $event)" />
      </template>
    </div>
    <div class="board-tools__view" role="group" aria-label="Outils de la vue">
      <BaseSearch v-if="!problem && tab === 'cards'" v-model="search" label="Chercher une carte du board" placeholder="Titre, brief, numéro…" data-test="board-search" />
      <UButton v-if="!problem && tab === 'cards'" :icon="dense ? 'i-lucide-unfold-vertical' : 'i-lucide-fold-vertical'" :aria-label="dense ? 'Déplier les cartes' : 'Replier les cartes'" :title="dense ? 'Déplier les cartes' : 'Replier les cartes'" color="neutral" variant="outline" data-test="board-dense" @click="$emit('fold')" />
      <BaseSegmented :model-value="tab" :options="BOARD_TABS" label="Vue du board" data-test="board-tab" @update:model-value="$emit('tab', $event)" />
    </div>
  </div>
</template>
