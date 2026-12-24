<script setup lang="ts">
import type { BoardLook } from "../../utils/boards";

defineProps<{ busy: boolean; error: string; icons: readonly string[]; colors: readonly string[] }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<BoardLook>("form", { required: true });
const { t } = useI18n();
function set(field: keyof BoardLook, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
const icon = computed({ get: () => form.value.icon, set: (v: string) => set("icon", v) });
const color = computed({ get: () => form.value.color, set: (v: string) => set("color", v) });
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="t('board.editLook.title')" :submit="t('board.editLook.submit')" :busy="busy" :error="error" :ready="canSetBoardLook(form)" data-test="board-edit" @submit="$emit('submit')">
    <UFormField :label="t('board.editLook.name')" required><UInput :model-value="form.name" class="field-wide" autofocus data-test="board-edit-name" @update:model-value="(v) => set('name', v)" /></UFormField>
    <UFormField :label="t('board.editLook.description')" :help="t('board.editLook.descriptionHelp')">
      <UTextarea :model-value="form.description" data-editor class="field-wide" :rows="5" data-test="board-edit-description" @update:model-value="(v) => set('description', v)" />
    </UFormField>
    <UFormField :label="t('board.editLook.icon')">
      <select v-model="icon" class="board-move" data-test="board-edit-icon">
        <option v-for="i in icons" :key="i" :value="i">{{ i }}</option>
      </select>
    </UFormField>
    <UFormField :label="t('board.editLook.color')">
      <select v-model="color" class="board-move" data-test="board-edit-color">
        <option value="">{{ t('board.editLook.none') }}</option>
        <option v-for="c in colors" :key="c" :value="c">{{ c }}</option>
      </select>
    </UFormField>
  </BaseFormDialog>
</template>
