<script setup lang="ts">
// Change a board's own words: its name, its description, its icon and its colour, among those the brick serves. Presenter: the page
// holds the form (v-model:form) and sends it (useBoard); the file's other words are not here.
import type { BoardLook } from "../../utils/boards";

defineProps<{ busy: boolean; error: string; icons: readonly string[]; colors: readonly string[] }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<BoardLook>("form", { required: true });
const { t } = useI18n();
function set(field: keyof BoardLook, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="t('board.editLook.title')" :submit="t('board.editLook.submit')" :busy="busy" :error="error" :ready="canSetBoardLook(form)" data-test="board-edit" @submit="$emit('submit')">
    <UFormField :label="t('board.editLook.name')" required><UInput :model-value="form.name" class="field-wide" autofocus data-test="board-edit-name" @update:model-value="(v) => set('name', v)" /></UFormField>
    <UFormField :label="t('board.editLook.description')" :help="t('board.editLook.descriptionHelp')">
      <UTextarea :model-value="form.description" data-editor class="field-wide" :rows="5" data-test="board-edit-description" @update:model-value="(v) => set('description', v)" />
    </UFormField>
    <UFormField :label="t('board.editLook.icon')">
      <select :value="form.icon" class="board-move" data-test="board-edit-icon" @change="(e) => set('icon', (e.target as HTMLSelectElement).value)">
        <option v-for="i in icons" :key="i" :value="i">{{ i }}</option>
      </select>
    </UFormField>
    <UFormField :label="t('board.editLook.color')">
      <select :value="form.color" class="board-move" data-test="board-edit-color" @change="(e) => set('color', (e.target as HTMLSelectElement).value)">
        <option value="">{{ t('board.editLook.none') }}</option>
        <option v-for="c in colors" :key="c" :value="c">{{ c }}</option>
      </select>
    </UFormField>
  </BaseFormDialog>
</template>
