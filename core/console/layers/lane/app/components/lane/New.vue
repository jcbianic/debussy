<script setup lang="ts">
// Open a lane on a board: its id (which names its branch), its title, what it covers, its type (the board's lane types, the first the
// default) and where it lands (the trunk, or a lane the brick says can be one); the brick judges the rest and says why it refuses.
// Presenter: the page holds the form (v-model:form) and sends it (useLaneOpening).
import type { LaneType, NewLaneForm } from "../../utils/lanes";

defineProps<{ busy: boolean; error: string; types: LaneType[]; destinations: string[] }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewLaneForm>("form", { required: true });
function set(field: keyof NewLaneForm, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
const chosen = (e: Event) => (e.target as HTMLSelectElement).value;
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Nouvelle lane" trigger="Nouvelle lane" submit="Ouvrir" :busy="busy" :error="error" :ready="canOpenLane(form)" data-test="lane-new" @submit="$emit('submit')">
    <UFormField label="Id" required help="il nomme la branche de la lane"><UInput :model-value="form.id" class="field-wide" autofocus data-test="lane-new-id" @update:model-value="(v) => set('id', v)" /></UFormField>
    <UFormField label="Titre" required help="ce qu'elle est, en quelques mots"><UInput :model-value="form.title" class="field-wide" data-test="lane-new-title" @update:model-value="(v) => set('title', v)" /></UFormField>
    <UFormField v-if="types.length" label="Type" help="il ne change plus après l'ouverture">
      <select :value="form.type" class="lane-select" data-test="lane-new-type" @change="(e) => set('type', chosen(e))">
        <option v-for="(t, i) in types" :key="t.id" :value="i === 0 ? '' : t.id">{{ t.label }}</option>
      </select>
    </UFormField>
    <UFormField label="Atterrit dans">
      <select :value="form.destination" class="lane-select" data-test="lane-new-destination" @change="(e) => set('destination', chosen(e))">
        <option value="">{{ laneLandsText({ destination: "" }) }}</option>
        <option v-for="id in destinations" :key="id" :value="id">{{ laneLandsText({ destination: id }) }}</option>
      </select>
    </UFormField>
    <UFormField label="Ce qu'elle couvre"><UTextarea :model-value="form.brief" class="field-wide" :rows="6" data-test="lane-new-brief" @update:model-value="(v) => set('brief', v)" /></UFormField>
  </BaseFormDialog>
</template>
