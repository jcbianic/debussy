<script setup lang="ts">
// Le formulaire d'une nouvelle session : un nom, un premier message, un dossier de travail, un fil et un modèle (facultatifs).
// Présentateur : la page tient le formulaire (v-model:form) et l'envoie (useSessionCreation) ; chaque champ rend un formulaire neuf.
import type { NewSession } from "../../utils/sessions";

defineProps<{ busy: boolean; error: string; ready: boolean }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewSession>("form", { required: true });
function set(field: keyof NewSession, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Nouvelle session" trigger="Nouvelle session" submit="Démarrer" :busy="busy" :error="error" :ready="ready" data-test="new-session" @submit="$emit('submit')">
    <UFormField label="Nom" help="minuscules, chiffres, . _ -" required><UInput :model-value="form.name" class="field-wide" placeholder="ma-session" @update:model-value="(v) => set('name', v)" /></UFormField>
    <UFormField label="Premier message" required><UTextarea :model-value="form.text" class="field-wide" :rows="4" @update:model-value="(v) => set('text', v)" /></UFormField>
    <UFormField label="Dossier de travail"><UInput :model-value="form.cwd" class="field-wide" placeholder="/chemin/du/projet" @update:model-value="(v) => set('cwd', v)" /></UFormField>
    <UFormField label="Fil" help="la ligne de travail à laquelle la session appartient"><UInput :model-value="form.thread" class="field-wide" placeholder="facultatif" @update:model-value="(v) => set('thread', v)" /></UFormField>
    <UFormField label="Modèle"><UInput :model-value="form.model" class="field-wide" placeholder="sonnet (par défaut)" @update:model-value="(v) => set('model', v)" /></UFormField>
  </BaseFormDialog>
</template>
