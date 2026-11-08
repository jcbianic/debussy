<script setup lang="ts">
// Créer une session : un premier message, un modèle et un effort (choix fermés). Le nom, le dossier et le fil sont facultatifs et
// repliés : le plus souvent le Directeur n'en donne pas, le nom est alors généré. L'owner est le Directeur.
const emit = defineEmits<{ created: [name: string] }>();
const api = useSessionsApi();
const open = ref(false);
const form = reactive(emptyForm());
const error = ref("");
const busy = ref(false);

async function submit() {
  busy.value = true; error.value = "";
  try {
    const t = await api.create(toRequest(form));
    open.value = false;
    Object.assign(form, emptyForm());
    emit("created", t.name);
  } catch (e) { error.value = errorText(e); } finally { busy.value = false; }
}
</script>

<template>
  <UModal v-model:open="open" title="Nouvelle session">
    <UButton icon="i-lucide-plus" label="Nouvelle session" data-test="new-session" />
    <template #body>
      <form class="form-stack" @submit.prevent="submit">
        <UFormField label="Premier message" required><UTextarea v-model="form.text" class="field-wide" :rows="5" autofocus /></UFormField>
        <UFormField label="Modèle"><BaseSegmented v-model="form.model" :options="MODELS" label="Modèle" data-test="model" /></UFormField>
        <UFormField label="Effort" help="le temps de réflexion que Claude s'accorde"><BaseSegmented v-model="form.effort" :options="EFFORTS" label="Effort" data-test="effort" /></UFormField>
        <details class="form-more">
          <summary>Plus d'options</summary>
          <div class="form-stack">
            <UFormField label="Nom" help="facultatif : généré s'il est vide. minuscules, chiffres, . _ -"><UInput v-model="form.name" class="field-wide" placeholder="généré" data-test="name" /></UFormField>
            <UFormField label="Dossier de travail"><UInput v-model="form.cwd" class="field-wide" placeholder="/chemin/du/projet" /></UFormField>
            <UFormField label="Fil" help="la ligne de travail à laquelle la session appartient"><UInput v-model="form.thread" class="field-wide" placeholder="facultatif" /></UFormField>
          </div>
        </details>
        <BaseNotice v-if="error" tone="bad">{{ error }}</BaseNotice>
        <UButton type="submit" label="Démarrer" :loading="busy" :disabled="!canStart(form)" />
      </form>
    </template>
  </UModal>
</template>
