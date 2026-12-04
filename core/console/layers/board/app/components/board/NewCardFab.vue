<script setup lang="ts">
// The floating button that puts a card on any board, from any page: a tab per board that can take one (the context), then the form of a new card
// (BoardNewCard) with the types and the birth state of the board chosen, and the tuning region (ADR 0115) when the type chosen offers it. Presenter: the layout holds what it shows (useBoardFab) and sends it.
import type { BoardView, NewBoardCard } from "../../utils/boards";

const props = defineProps<{ boards: BoardView[]; busy: boolean; error: string }>();
const open = defineModel<boolean>("open", { required: true });
const board = defineModel<string>("board", { required: true });
const form = defineModel<NewBoardCard>("form", { required: true });
const chosen = computed(() => props.boards.find((b) => b.id === board.value));
const type = computed(() => chosen.value?.types.find((ty) => ty.id === form.value.type) ?? chosen.value?.types[0]);   // the type the card will have: the first by default
watch(board, () => { const { tuning: _other, ...rest } = form.value; form.value = rest; });   // another board is other agents: what was chosen for the tuning goes
const { t } = useI18n();
defineEmits<{ submit: [] }>();
</script>

<template>
  <div v-if="boards.length">
    <button type="button" class="card-fab" :aria-label="t('board.fab.new')" :title="t('board.fab.new')" data-test="card-fab" @click="open = true"><UIcon name="i-lucide-plus" /></button>
    <BoardNewCard v-model:open="open" v-model:form="form" :types="chosen?.types ?? []" :states="chosen?.states ?? []" :born="chosen?.states.find((s) => s.start)?.label" :busy="busy" :error="error" trigger="" @submit="$emit('submit')">
      <template #top>
        <BaseSegmented v-model="board" :options="boards.map((b) => ({ id: b.id, label: b.name, tag: b.id }))" :label="t('board.fab.board')" class="card-fab__boards" data-test="card-fab-boards" />
      </template>
      <template #last>
        <BoardTuningRegion v-if="type?.handler?.tunable" :tuning="form.tuning" :board="board" :type="type.id" @update:tuning="(v) => (form = { ...form, tuning: v })" />
      </template>
    </BoardNewCard>
  </div>
</template>
