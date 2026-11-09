<script setup lang="ts">
// Put a card on the board: a title (the only one required), what is asked, and its type when the board declares several (the first by
// default); it is born in the board's first state. A card is created here, in its board. Presenter: the page holds the form
// (v-model:form) and sends it (useBoard).
import type { BoardCardType, NewBoardCard } from "../../utils/boards";

withDefaults(defineProps<{ busy: boolean; error: string; types?: BoardCardType[] }>(), { types: () => [] });
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewBoardCard>("form", { required: true });
function set(field: keyof NewBoardCard, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Nouvelle carte" trigger="Nouvelle carte" submit="Poser" :busy="busy" :error="error" :ready="!!form.title.trim()" data-test="board-new-card" @submit="$emit('submit')">
    <UFormField label="Titre" required help="ce qui est à faire, en quelques mots ; elle naît dans le premier état du board"><UInput :model-value="form.title" class="field-wide" autofocus data-test="board-new-card-title" @update:model-value="(v) => set('title', v)" /></UFormField>
    <UFormField v-if="types.length > 1" label="Type">
      <select :value="form.type" class="board-move" data-test="board-new-card-type" @change="(e) => set('type', (e.target as HTMLSelectElement).value)">
        <option v-for="(t, i) in types" :key="t.id" :value="i === 0 ? '' : t.id">{{ t.label }}</option>
      </select>
    </UFormField>
    <UFormField label="Ce qui est demandé"><UTextarea :model-value="form.brief" class="field-wide" :rows="6" data-test="board-new-card-brief" @update:model-value="(v) => set('brief', v)" /></UFormField>
  </BaseFormDialog>
</template>
