<script setup lang="ts">
// Le formulaire d'une nouvelle carte : un titre (seul requis) et ce qui est demandé. Le board et l'état de départ sont facultatifs et
// repliés : ce sont des noms libres tant que la brique Board n'existe pas. Présentateur : la page tient le formulaire (v-model:form) et
// l'envoie (useCardCreation).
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
        <UFormField label="Board" help="le board où elle est posée, fixé à la création. minuscules, chiffres, . _ -"><UInput :model-value="form.board" class="field-wide" placeholder="aucun" data-test="new-card-board" @update:model-value="(v) => set('board', v)" /></UFormField>
        <UFormField label="État de départ" help="un mot ; c'est le board qui lui donnera un sens"><UInput :model-value="form.state" class="field-wide" placeholder="aucun" data-test="new-card-state" @update:model-value="(v) => set('state', v)" /></UFormField>
      </div>
    </details>
  </BaseFormDialog>
</template>
