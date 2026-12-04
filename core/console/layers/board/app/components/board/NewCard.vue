<script setup lang="ts">
// Put a card on the board: its type first, as joined buttons, when the board declares several (the first by default), then what is asked, then a title (one of the two is enough: left empty,
// the handler gives it one); what it asks for its next step (BaseAsk, flat: the step is implicit, the first after its birth that makes something demandable, ADR 0044 D3; the later ones are asked at a verdict or by a demand of their own); it is born in the board's state marked as its start (`born`, its label). A card is created here, in its board. Presenter: the page holds the form
// (v-model:form) and sends it (useBoard). `trigger` is the button that opens it (none: the page opens it, as the floating one does); the slot
// `top` is above the fields, `last` below them (the tuning, when the type offers it: the page puts its region there).
import type { BoardCardType, BoardState, NewBoardCard } from "../../utils/boards";

const props = withDefaults(defineProps<{ busy: boolean; error: string; types?: BoardCardType[]; states?: BoardState[]; born?: string; trigger?: string; title?: string }>(), { types: () => [], states: () => [], born: "", trigger: undefined, title: undefined });
const open = defineModel<boolean>("open", { required: true });
const { t } = useI18n();
const form = defineModel<NewBoardCard>("form", { required: true });
function set(field: "title" | "brief" | "type", v: string | number) {
  if (field !== "type") { form.value = { ...form.value, [field]: String(v) }; return; }
  const { tuning: _other, ...rest } = form.value;   // another type may not declare what was asked, and is another agent: its tuning starts over
  form.value = { ...rest, type: String(v), ask: emptyAsk() };
}
const chosen = computed(() => props.types.find((t) => t.id === form.value.type) ?? props.types[0]);
const asked = computed(() => chosen.value?.artifacts ?? []);   // the types the card's type declares
const steps = computed(() => {   // the first step ahead of its birth on its type's path (a type without a path: the board's) that makes something demandable
  const path = chosen.value?.states?.length ? chosen.value.states : props.states.map((s) => s.id);
  const ahead = path.slice(path.indexOf(chosen.value?.birth || props.states.find((s) => s.start)?.id || "") + 1);
  return props.states.filter((s) => ahead.includes(s.id) && s.demandable.length).map((s) => ({ state: s.id, label: s.label, demandable: s.demandable })).slice(0, 1);
});
const where = computed(() => (props.born ? t("board.newCard.bornIn", { state: props.born }) : t("board.newCard.bornInDefault")));
const named = computed(() => ({ trigger: props.trigger ?? t("board.card.new"), title: props.title ?? t("board.card.new") }));   // the defaults say the words of the reader's language
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="named.title" :trigger="named.trigger" :submit="t('board.newCard.submit')" :busy="busy" :error="error" :ready="canCreateBoardCard(form)" data-test="board-new-card" @submit="$emit('submit')">
    <slot name="top" />
    <UFormField v-if="types.length > 1" :label="t('board.newCard.type')">
      <BaseSegmented :model-value="form.type" :options="types.map((ty, i) => ({ id: i === 0 ? '' : ty.id, label: ty.label }))" :label="t('board.newCard.type')" class="board-new-card__types" data-test="board-new-card-type" @update:model-value="(v) => set('type', v)" />
    </UFormField>
    <UFormField :label="t('board.newCard.brief')"><BaseComposer surface="card-brief" mode="form" :model-value="form.brief" :files="form.files" autofocus data-test="board-new-card-brief" @update:model-value="(v) => set('brief', v)" @update:files="(files) => (form = { ...form, files: files ?? [] })" @submit="canCreateBoardCard(form) && $emit('submit')" /></UFormField>
    <UFormField :label="t('board.newCard.title')" :help="t('board.newCard.titleHelp', { where })"><UInput :model-value="form.title" class="field-wide" data-test="board-new-card-title" @update:model-value="(v) => set('title', v)" /></UFormField>
    <BaseAsk flat :title="t('board.newCard.ask')" :types="asked" :steps="steps" :form="form.ask" @update:form="(ask) => (form = { ...form, ask })" />
    <slot name="last" />
  </BaseFormDialog>
</template>
