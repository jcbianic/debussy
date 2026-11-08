<script setup lang="ts">
// Créer une session : un nom, un premier message, un dossier de travail, un fil et un modèle (facultatifs). L'owner est le Directeur.
const emit = defineEmits<{ created: [name: string] }>();
const api = useSessionsApi();
const open = ref(false);
const form = reactive({ name: "", text: "", cwd: "", model: "", thread: "" });
const error = ref("");
const busy = ref(false);

async function submit() {
  busy.value = true; error.value = "";
  try {
    const t = await api.create({ ...form });
    open.value = false;
    Object.assign(form, { name: "", text: "", cwd: "", model: "", thread: "" });
    emit("created", t.name);
  } catch (e) { error.value = errorText(e); } finally { busy.value = false; }
}
</script>

<template>
  <UModal v-model:open="open" title="Nouvelle session">
    <UButton icon="i-lucide-plus" label="Nouvelle session" data-test="new-session" />
    <template #body>
      <form class="form-stack" @submit.prevent="submit">
        <UFormField label="Nom" help="minuscules, chiffres, . _ -" required><UInput v-model="form.name" class="field-wide" placeholder="ma-session" /></UFormField>
        <UFormField label="Premier message" required><UTextarea v-model="form.text" class="field-wide" :rows="4" /></UFormField>
        <UFormField label="Dossier de travail"><UInput v-model="form.cwd" class="field-wide" placeholder="/chemin/du/projet" /></UFormField>
        <UFormField label="Fil" help="la ligne de travail à laquelle la session appartient"><UInput v-model="form.thread" class="field-wide" placeholder="facultatif" /></UFormField>
        <UFormField label="Modèle"><UInput v-model="form.model" class="field-wide" placeholder="sonnet (par défaut)" /></UFormField>
        <UAlert v-if="error" color="error" variant="subtle" :title="error" />
        <UButton type="submit" label="Démarrer" :loading="busy" :disabled="!form.name || !form.text" />
      </form>
    </template>
  </UModal>
</template>
