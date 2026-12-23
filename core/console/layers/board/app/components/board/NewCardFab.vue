<script setup lang="ts">
import type { BoardView, NewBoardCard } from "../../utils/boards";

const props = defineProps<{ boards: BoardView[]; busy: boolean; error: string }>();
const open = defineModel<boolean>("open", { required: true });
const board = defineModel<string>("board", { required: true });
const form = defineModel<NewBoardCard>("form", { required: true });
const chosen = computed(() => props.boards.find((b) => b.id === board.value));
const type = computed(() => chosen.value?.types.find((ty) => ty.id === form.value.type) ?? chosen.value?.types[0]);
watch(board, () => { const { tuning: _other, ...rest } = form.value; form.value = rest; });
const { t } = useI18n();
defineEmits<{ submit: [] }>();
</script>

<template>
  <div v-if="boards.length">
    <UTooltip :text="t('board.fab.new')" :content="{ side: 'left' }">
      <button type="button" class="card-fab" :aria-label="t('board.fab.new')" data-test="card-fab" @click="open = true"><UIcon name="i-lucide-plus" /></button>
    </UTooltip>
    <BoardNewCard v-model:open="open" v-model:form="form" :types="chosen?.types ?? []" :states="chosen?.states ?? []" :born="chosen?.states.find((s) => s.start)?.label" :busy="busy" :error="error" :ready="!!chosen" trigger="" @submit="$emit('submit')">
      <template #top>
        <p class="field-hint" data-test="card-fab-when">{{ t('board.fab.when') }}</p>
        <UFormField :label="t('board.fab.board')">
          <BaseSegmented v-model="board" :options="boards.map((b) => ({ id: b.id, label: b.name }))" :label="t('board.fab.board')" class="card-fab__boards" data-test="card-fab-boards" />
        </UFormField>
        <p v-if="!chosen" class="field-hint" data-test="card-fab-choose">{{ t('board.fab.choose') }}</p>
      </template>
      <template #last>
        <BoardTuningRegion v-if="type?.handler?.tunable" :tuning="form.tuning" :board="board" :type="type.id" @update:tuning="(v) => (form = { ...form, tuning: v })" />
      </template>
    </BoardNewCard>
  </div>
</template>
