<script setup lang="ts">
// Le formulaire d'un nouveau board : son id (seul requis : il nomme son fichier, boards/<id>.toml) et son nom. Sans définition, il part
// d'une définition de départ (trois états) qu'on édite ensuite ; on peut aussi coller la sienne, repliée. Présentateur : la page tient le
// formulaire (v-model:form) et l'envoie (useBoardCreation).
import type { NewBoard } from "../../utils/boards";

defineProps<{ busy: boolean; error: string; ready: boolean }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewBoard>("form", { required: true });
function set(field: keyof NewBoard, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Nouveau board" trigger="Nouveau board" submit="Créer" :busy="busy" :error="error" :ready="ready" data-test="new-board" @submit="$emit('submit')">
    <UFormField label="Id" required help="le nom de son fichier : minuscules, chiffres, . _ - (40 au plus) ; fixé à la création"><UInput :model-value="form.id" class="field-wide" autofocus data-test="new-board-id" @update:model-value="(v) => set('id', v)" /></UFormField>
    <UFormField label="Nom" help="ce que la console montre (par défaut : l'id)"><UInput :model-value="form.name" class="field-wide" data-test="new-board-name" @update:model-value="(v) => set('name', v)" /></UFormField>
    <details class="form-more">
      <summary>Coller une définition</summary>
      <UFormField label="Définition (TOML)" help="vide : une définition de départ à trois états, à éditer ensuite"><UTextarea :model-value="form.definition" class="field-wide board-editor" :rows="10" data-test="new-board-definition" @update:model-value="(v) => set('definition', v)" /></UFormField>
    </details>
  </BaseFormDialog>
</template>
