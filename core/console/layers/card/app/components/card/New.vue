<script setup lang="ts">
// The form of a new card: a title (the only one required) and what is asked. The board and the starting state are optional and folded: the board must exist, and a card put on it is born in
// its first state; without a board, the state is a free word. Presenter: the page holds the form (v-model:form) and sends it (useCardCreation).
import type { NewCard } from "../../utils/cards";

defineProps<{ busy: boolean; error: string; ready: boolean }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewCard>("form", { required: true });
function set(field: keyof NewCard, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Nouvelle carte" trigger="Nouvelle carte" submit="Créer" :busy="busy" :error="error" :ready="ready" data-test="new-card" @submit="$emit('submit')">
    <UFormField label="Titre" required help="ce qui est à faire, en quelques mots"><UInput :model-value="form.title" class="field-wide" autofocus data-test="new-card-title" @update:model-value="(v) => set('title', v)" /></UFormField>
    <UFormField label="Ce qui est demandé"><UTextarea :model-value="form.brief" class="field-wide" :rows="6" data-test="new-card-brief" @update:model-value="(v) => set('brief', v)" /></UFormField>
    <details class="form-more">
      <summary>Plus d'options</summary>
      <div class="form-stack">
        <UFormField label="Board" help="l'id d'un board existant, fixé à la création"><UInput :model-value="form.board" class="field-wide" placeholder="aucun" data-test="new-card-board" @update:model-value="(v) => set('board', v)" /></UFormField>
        <UFormField label="État de départ" help="un mot ; sur un board, son premier état (par défaut)"><UInput :model-value="form.state" class="field-wide" placeholder="aucun" data-test="new-card-state" @update:model-value="(v) => set('state', v)" /></UFormField>
      </div>
    </details>
  </BaseFormDialog>
</template>
