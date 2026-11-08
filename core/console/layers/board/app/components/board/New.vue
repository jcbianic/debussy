<script setup lang="ts">
// Le formulaire d'un nouveau board : son id (seul requis : il nomme son fichier, boards/<id>.toml), son nom, ce qu'il doit faire, en
// mots, et, repliés, son dépôt (le Product de l'instance par défaut) et le chemin de son clone (celui de Debussy par défaut). Une session
// écrit son fichier dans le dépôt de l'instance à partir de là. Présentateur : la page tient le formulaire
// (v-model:form) et l'envoie (useBoardCreation).
import type { NewBoard } from "../../utils/boards";

defineProps<{ busy: boolean; error: string; ready: boolean }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewBoard>("form", { required: true });
function set(field: keyof NewBoard, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Nouveau board" trigger="Nouveau board" submit="Demander" :busy="busy" :error="error" :ready="ready" data-test="new-board" @submit="$emit('submit')">
    <UFormField label="Id" required help="le nom de son fichier : minuscules, chiffres, . _ - (40 au plus) ; fixé à la création"><UInput :model-value="form.id" class="field-wide" autofocus data-test="new-board-id" @update:model-value="(v) => set('id', v)" /></UFormField>
    <UFormField label="Nom" help="ce que la console montre (par défaut : l'id)"><UInput :model-value="form.name" class="field-wide" data-test="new-board-name" @update:model-value="(v) => set('name', v)" /></UFormField>
    <UFormField label="Ce qu'il doit faire" help="ses états, ce qu'il faut pour entrer dans chacun… ; une session écrit son fichier dans le dépôt de l'instance"><UTextarea :model-value="form.brief" class="field-wide" :rows="6" data-test="new-board-brief" @update:model-value="(v) => set('brief', v)" /></UFormField>
    <details class="form-more">
      <summary>Dépôt et clone</summary>
      <div class="form-stack">
        <UFormField label="Dépôt" help="owner/name : le dépôt que ses cartes font avancer"><UInput :model-value="form.repository" class="field-wide" placeholder="le Product de l'instance" data-test="new-board-repository" @update:model-value="(v) => set('repository', v)" /></UFormField>
        <UFormField label="Clone" help="un chemin absolu de cette machine, où son dépôt est cloné"><UInput :model-value="form.clone" class="field-wide" placeholder="celui de Debussy, dans le runtime de l'instance" data-test="new-board-clone" @update:model-value="(v) => set('clone', v)" /></UFormField>
      </div>
    </details>
  </BaseFormDialog>
</template>
