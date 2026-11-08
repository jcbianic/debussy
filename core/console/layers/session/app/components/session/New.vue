<script setup lang="ts">
// Le formulaire d'une nouvelle session : un nom, un premier message, un dossier de travail, un fil et un modèle (facultatifs).
// Présentateur : la page tient le formulaire et l'envoie (useSessionCreation).
import type { NewSession } from "../../utils/sessions";

defineProps<{ form: NewSession; busy: boolean; error: string; ready: boolean }>();
const open = defineModel<boolean>("open", { required: true });
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Nouvelle session" trigger="Nouvelle session" submit="Démarrer" :busy="busy" :error="error" :ready="ready" data-test="new-session" @submit="$emit('submit')">
    <UFormField label="Nom" help="minuscules, chiffres, . _ -" required><UInput v-model="form.name" class="field-wide" placeholder="ma-session" /></UFormField>
    <UFormField label="Premier message" required><UTextarea v-model="form.text" class="field-wide" :rows="4" /></UFormField>
    <UFormField label="Dossier de travail"><UInput v-model="form.cwd" class="field-wide" placeholder="/chemin/du/projet" /></UFormField>
    <UFormField label="Fil" help="la ligne de travail à laquelle la session appartient"><UInput v-model="form.thread" class="field-wide" placeholder="facultatif" /></UFormField>
    <UFormField label="Modèle"><UInput v-model="form.model" class="field-wide" placeholder="sonnet (par défaut)" /></UFormField>
  </BaseFormDialog>
</template>
