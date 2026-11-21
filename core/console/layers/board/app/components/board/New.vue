<script setup lang="ts">
// The form of a new board: its name (the only field required; the system emits its id, which names its file, ADR 0076), what it must do,
// in words, and, folded, its repository (the instance's Product by default) and the path of its clone (Debussy's by default). Its Board
// Steward is born and writes its file in the instance's repository from there. Presenter: the page holds the form (v-model:form) and
// sends it (useBoardCreation).
import type { NewBoard } from "../../utils/boards";

defineProps<{ busy: boolean; error: string; ready: boolean }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewBoard>("form", { required: true });
function set(field: "name" | "brief" | "repository" | "clone", v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Nouveau board" trigger="Nouveau board" submit="Demander" :busy="busy" :error="error" :ready="ready" data-test="new-board" @submit="$emit('submit')">
    <UFormField label="Nom" required help="ce que la console montre ; son id est émis par Debussy, deux boards peuvent porter le même nom"><UInput :model-value="form.name" class="field-wide" autofocus data-test="new-board-name" @update:model-value="(v) => set('name', v)" /></UFormField>
    <UFormField label="Ce qu'il doit faire" help="ses états, ce qu'il faut pour entrer dans chacun… ; son Steward naît et écrit son fichier dans le dépôt de l'instance"><BaseComposer surface="board-brief" mode="form" :model-value="form.brief" :files="form.files" data-test="new-board-brief" @update:model-value="(v) => set('brief', v)" @update:files="(files) => (form = { ...form, files: files ?? [] })" @submit="ready && $emit('submit')" /></UFormField>
    <details class="form-more">
      <summary>Dépôt et clone</summary>
      <div class="form-stack">
        <UFormField label="Dépôt" help="owner/name : le dépôt que ses cartes font avancer"><UInput :model-value="form.repository" class="field-wide" placeholder="le Product de l'instance" data-test="new-board-repository" @update:model-value="(v) => set('repository', v)" /></UFormField>
        <UFormField label="Clone" help="un chemin absolu de cette machine, où son dépôt est cloné"><UInput :model-value="form.clone" class="field-wide" placeholder="celui de Debussy, dans le runtime de l'instance" data-test="new-board-clone" @update:model-value="(v) => set('clone', v)" /></UFormField>
      </div>
    </details>
  </BaseFormDialog>
</template>
