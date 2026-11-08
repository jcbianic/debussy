<script setup lang="ts">
// Poser une carte sur le board : un titre (seul requis) et ce qui est demandé ; elle naît dans son premier état. Une carte se crée ici,
// dans son board. Présentateur : la page tient le formulaire (v-model:form) et l'envoie (useBoard).
import type { NewBoardCard } from "../../utils/boards";

defineProps<{ busy: boolean; error: string }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewBoardCard>("form", { required: true });
function set(field: keyof NewBoardCard, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Nouvelle carte" trigger="Nouvelle carte" submit="Poser" :busy="busy" :error="error" :ready="!!form.title.trim()" data-test="board-new-card" @submit="$emit('submit')">
    <UFormField label="Titre" required help="ce qui est à faire, en quelques mots ; elle naît dans le premier état du board"><UInput :model-value="form.title" class="field-wide" autofocus data-test="board-new-card-title" @update:model-value="(v) => set('title', v)" /></UFormField>
    <UFormField label="Ce qui est demandé"><UTextarea :model-value="form.brief" class="field-wide" :rows="6" data-test="board-new-card-brief" @update:model-value="(v) => set('brief', v)" /></UFormField>
  </BaseFormDialog>
</template>
