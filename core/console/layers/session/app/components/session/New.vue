<script setup lang="ts">
// Le formulaire d'une nouvelle session : un premier message, un modèle et un effort (choix fermés). Le nom, le dossier de travail, le
// rôle et le fil sont facultatifs et repliés : le plus souvent le Directeur n'en donne pas, et le nom est alors généré. Il est l'owner.
// Présentateur : la page tient le formulaire (v-model:form) et l'envoie (useSessionCreation).
import type { NewSession } from "../../utils/sessions";

defineProps<{ busy: boolean; error: string; ready: boolean }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewSession>("form", { required: true });
function set(field: keyof NewSession, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Nouvelle session" trigger="Nouvelle session" submit="Démarrer" :busy="busy" :error="error" :ready="ready" data-test="new-session" @submit="$emit('submit')">
    <UFormField label="Premier message" required><UTextarea :model-value="form.text" class="field-wide" :rows="5" autofocus @update:model-value="(v) => set('text', v)" /></UFormField>
    <UFormField label="Modèle"><BaseSegmented :model-value="form.model" :options="MODELS" label="Modèle" data-test="model" @update:model-value="(v) => set('model', v)" /></UFormField>
    <UFormField label="Effort" help="le temps de réflexion que Claude s'accorde"><BaseSegmented :model-value="form.effort" :options="EFFORTS" label="Effort" data-test="effort" @update:model-value="(v) => set('effort', v)" /></UFormField>
    <details class="form-more">
      <summary>Plus d'options</summary>
      <div class="form-stack">
        <UFormField label="Nom" help="facultatif : généré s'il est vide. minuscules, chiffres, . _ -"><UInput :model-value="form.name" class="field-wide" placeholder="généré" data-test="name" @update:model-value="(v) => set('name', v)" /></UFormField>
        <UFormField label="Dossier de travail"><UInput :model-value="form.cwd" class="field-wide" placeholder="/chemin/du/projet" @update:model-value="(v) => set('cwd', v)" /></UFormField>
        <UFormField label="Rôle" help="facultatif : ce que la session fait"><UInput :model-value="form.role" class="field-wide" placeholder="aucun" data-test="role" @update:model-value="(v) => set('role', v)" /></UFormField>
        <UFormField label="Fil" help="la ligne de travail à laquelle la session appartient"><UInput :model-value="form.thread" class="field-wide" placeholder="facultatif" @update:model-value="(v) => set('thread', v)" /></UFormField>
      </div>
    </details>
  </BaseFormDialog>
</template>
