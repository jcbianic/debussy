<script setup lang="ts">
// Ask the board for a card type: its id (a word), its label, and in words what it is for (its path, when to choose it). The board's
// steward writes it in the board's file, with the Director if need be; the board takes no card before it has one (ADR 0030).
// Presenter: the page holds the form (v-model:form) and sends it (useBoard).
import type { NewBoardType } from "../../utils/boards";

defineProps<{ busy: boolean; error: string }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewBoardType>("form", { required: true });
function set(field: "id" | "label" | "brief", v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Nouveau type de carte" trigger="Créer un type de carte" submit="Demander au Steward" :busy="busy" :error="error" :ready="canAskBoardType(form)" data-test="board-new-type" @submit="$emit('submit')">
    <UFormField label="Id" required help="un mot : minuscules, chiffres, _ -"><UInput :model-value="form.id" class="field-wide" autofocus data-test="board-new-type-id" @update:model-value="(v) => set('id', v)" /></UFormField>
    <UFormField label="Libellé"><UInput :model-value="form.label" class="field-wide" data-test="board-new-type-label" @update:model-value="(v) => set('label', v)" /></UFormField>
    <UFormField label="Ce qu'il est" help="son chemin parmi les états du board, quand le choisir ; le Steward du board l'écrit dans son fichier">
      <BaseComposer surface="card-type" mode="form" :model-value="form.brief" :files="form.files" data-test="board-new-type-brief" @update:model-value="(v) => set('brief', v)" @update:files="(files) => (form = { ...form, files: files ?? [] })" @submit="canAskBoardType(form) && $emit('submit')" />
    </UFormField>
  </BaseFormDialog>
</template>
