<script setup lang="ts">
// Put a card on the board: what is asked first, then a title (one of the two is enough: left empty, the handler gives it one), and its type when the board declares several (the first by
// default); what it asks for its next step (BaseAsk); it is born in the board's state marked as its start (`born`, its label). A card is created here, in its board. Presenter: the page holds the form
// (v-model:form) and sends it (useBoard). `trigger` is the button that opens it (none: the page opens it, as the floating one does); the slot
// `top` is above the fields.
import type { BoardCardType, BoardState, NewBoardCard } from "../../utils/boards";

const props = withDefaults(defineProps<{ busy: boolean; error: string; types?: BoardCardType[]; states?: BoardState[]; born?: string; trigger?: string; title?: string }>(), { types: () => [], states: () => [], born: "", trigger: "Nouvelle carte", title: "Nouvelle carte" });
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<NewBoardCard>("form", { required: true });
function set(field: "title" | "brief" | "type", v: string | number) {
  form.value = { ...form.value, [field]: String(v), ...(field === "type" ? { ask: emptyAsk() } : {}) };   // another type may not declare what was asked
}
const chosen = computed(() => props.types.find((t) => t.id === form.value.type) ?? props.types[0]);
const asked = computed(() => chosen.value?.artifacts ?? []);   // the types the card's type declares
const steps = computed(() => {   // the steps ahead of its birth on its type's path (a type without a path: the board's) that make something demandable
  const path = chosen.value?.states?.length ? chosen.value.states : props.states.map((s) => s.id);
  const ahead = path.slice(path.indexOf(chosen.value?.birth || props.states.find((s) => s.start)?.id || "") + 1);
  return props.states.filter((s) => ahead.includes(s.id) && s.demandable.length).map((s) => ({ state: s.id, label: s.label, demandable: s.demandable }));
});
const where = computed(() => (props.born ? `dans l'état « ${props.born} »` : "dans l'état de naissance du board"));
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="title" :trigger="trigger" submit="Poser" :busy="busy" :error="error" :ready="canCreateBoardCard(form)" data-test="board-new-card" @submit="$emit('submit')">
    <slot name="top" />
    <UFormField label="Ce qui est demandé"><BaseComposer surface="card-brief" mode="form" :model-value="form.brief" :files="form.files" autofocus data-test="board-new-card-brief" @update:model-value="(v) => set('brief', v)" @update:files="(files) => (form = { ...form, files: files ?? [] })" @submit="canCreateBoardCard(form) && $emit('submit')" /></UFormField>
    <UFormField label="Titre" :help="`laisser vide : le handler le posera ; elle naît ${where}`"><UInput :model-value="form.title" class="field-wide" data-test="board-new-card-title" @update:model-value="(v) => set('title', v)" /></UFormField>
    <UFormField v-if="types.length > 1" label="Type">
      <select :value="form.type" class="board-move" data-test="board-new-card-type" @change="(e) => set('type', (e.target as HTMLSelectElement).value)">
        <option v-for="(t, i) in types" :key="t.id" :value="i === 0 ? '' : t.id">{{ t.label }}</option>
      </select>
    </UFormField>
    <BaseAsk :types="asked" :steps="steps" :form="form.ask" @update:form="(ask) => (form = { ...form, ask })" />
  </BaseFormDialog>
</template>
