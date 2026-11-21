<script setup lang="ts">
// The form of a new board: its name (the only field required; the system emits its id, which names its file, ADR 0076), what it must do,
// in words, and, folded, its repository (the instance's Product by default) and the path of its clone (Debussy's by default). Its Board
// Steward is born and writes its file in the instance's repository from there. Presenter: the page holds the form (v-model:form) and
// sends it (useBoardCreation).
import type { NewBoard } from "../../utils/boards";

defineProps<{ busy: boolean; error: string; ready: boolean }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewBoard>("form", { required: true });
const { t } = useI18n();
function set(field: "name" | "brief" | "repository" | "clone", v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="t('board.new.title')" :trigger="t('board.new.title')" :submit="t('board.new.submit')" :busy="busy" :error="error" :ready="ready" data-test="new-board" @submit="$emit('submit')">
    <UFormField :label="t('board.new.name')" required :help="t('board.new.nameHelp')"><UInput :model-value="form.name" class="field-wide" autofocus data-test="new-board-name" @update:model-value="(v) => set('name', v)" /></UFormField>
    <UFormField :label="t('board.new.brief')" :help="t('board.new.briefHelp')"><BaseComposer surface="board-brief" mode="form" :model-value="form.brief" :files="form.files" data-test="new-board-brief" @update:model-value="(v) => set('brief', v)" @update:files="(files) => (form = { ...form, files: files ?? [] })" @submit="ready && $emit('submit')" /></UFormField>
    <details class="form-more">
      <summary>{{ t('board.new.more') }}</summary>
      <div class="form-stack">
        <UFormField :label="t('board.new.repository')" :help="t('board.new.repositoryHelp')"><UInput :model-value="form.repository" class="field-wide" :placeholder="t('board.new.repositoryPlaceholder')" data-test="new-board-repository" @update:model-value="(v) => set('repository', v)" /></UFormField>
        <UFormField :label="t('board.new.clone')" :help="t('board.new.cloneHelp')"><UInput :model-value="form.clone" class="field-wide" :placeholder="t('board.new.clonePlaceholder')" data-test="new-board-clone" @update:model-value="(v) => set('clone', v)" /></UFormField>
      </div>
    </details>
  </BaseFormDialog>
</template>
