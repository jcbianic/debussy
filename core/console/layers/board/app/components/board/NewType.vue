<script setup lang="ts">
// Ask the board for a card type: its id (a word), its label, and in words what it is for (its path, when to choose it). The board's
// steward writes it in the board's file, with the Director if need be; the board takes no card before it has one (ADR 0030).
// Presenter: the page holds the form (v-model:form) and sends it (useBoard).
import type { NewBoardType } from "../../utils/boards";

defineProps<{ busy: boolean; error: string }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewBoardType>("form", { required: true });
const { t } = useI18n();
function set(field: "id" | "label" | "brief", v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="t('board.newType.title')" :trigger="t('board.newType.trigger')" :submit="t('board.newType.submit')" :busy="busy" :error="error" :ready="canAskBoardType(form)" data-test="board-new-type" @submit="$emit('submit')">
    <UFormField :label="t('board.newType.id')" required :help="t('board.newType.idHelp')"><UInput :model-value="form.id" class="field-wide" autofocus data-test="board-new-type-id" @update:model-value="(v) => set('id', v)" /></UFormField>
    <UFormField :label="t('board.newType.label')"><UInput :model-value="form.label" class="field-wide" data-test="board-new-type-label" @update:model-value="(v) => set('label', v)" /></UFormField>
    <UFormField :label="t('board.newType.brief')" :help="t('board.newType.briefHelp')">
      <BaseComposer surface="card-type" mode="form" :model-value="form.brief" :files="form.files" data-test="board-new-type-brief" @update:model-value="(v) => set('brief', v)" @update:files="(files) => (form = { ...form, files: files ?? [] })" @submit="canAskBoardType(form) && $emit('submit')" />
    </UFormField>
  </BaseFormDialog>
</template>
