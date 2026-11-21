<script setup lang="ts">
// The form of a new session: a first message, a model and an effort (closed choices). The name, the working folder, the role and the
// thread are optional and folded: most often the Director gives none, and the name is then generated. They are the owner. Presenter:
// the page holds the form (v-model:form) and sends it (useSessionCreation).
import type { NewSession } from "../../utils/sessions";

defineProps<{ busy: boolean; error: string; ready: boolean }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewSession>("form", { required: true });
function set(field: Exclude<keyof NewSession, "files">, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Nouvelle session" trigger="Nouvelle session" submit="Démarrer" :busy="busy" :error="error" :ready="ready" data-test="new-session" @submit="$emit('submit')">
    <UFormField label="Premier message" required><BaseComposer surface="session-first" mode="form" :model-value="form.text" :files="form.files" autofocus data-test="new-session-text" @update:model-value="(v) => set('text', v)" @update:files="(files) => (form = { ...form, files: files ?? [] })" @submit="ready && $emit('submit')" /></UFormField>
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
