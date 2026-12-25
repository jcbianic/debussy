<script setup lang="ts">
import type { BoardCardType, BoardState, NewBoardCard } from "../../utils/boards";

const props = withDefaults(defineProps<{ busy: boolean; error: string; types?: (Pick<BoardCardType, "id" | "label"> & Partial<BoardCardType>)[]; states?: BoardState[]; born?: string; trigger?: string; title?: string; ready?: boolean }>(), { ready: true, types: () => [], states: () => [], born: "", trigger: undefined, title: undefined });
const open = defineModel<boolean>("open", { required: true });
const { t } = useI18n();
const form = defineModel<NewBoardCard>("form", { required: true });
function set(field: "title" | "brief" | "type", v: string | number) {
  if (field !== "type") { form.value = { ...form.value, [field]: String(v) }; return; }
  const { tuning: _other, ...rest } = form.value;   // another type may not declare what was asked, and is another agent: its tuning starts over
  form.value = { ...rest, type: String(v), ask: emptyAsk() };
}
const can = computed(() => props.ready && canCreateBoardCard(form.value));
const chosen = computed(() => props.types.find((t) => t.id === form.value.type) ?? props.types[0]);
const asked = computed(() => chosen.value?.artifacts ?? []);   // the types the card's type declares
const steps = computed(() => {   // the first step ahead of its birth on its type's path (a type without a path: the board's) that makes something demandable
  const path = chosen.value?.states?.length ? chosen.value.states : props.states.map((s) => s.id);
  const ahead = path.slice(path.indexOf(chosen.value?.birth || props.states.find((s) => s.start)?.id || "") + 1);
  return props.states.filter((s) => ahead.includes(s.id) && s.demandable.length).map((s) => ({ state: s.id, label: s.label, demandable: s.demandable })).slice(0, 1);
});
const nameless = computed(() => props.states.some((s) => s.id === props.born && s.label === s.id));   // a state with no label of its own reads as its id, which says nothing
const where = computed(() => (props.born && !nameless.value ? t("board.newCard.bornIn", { state: props.born }) : t("board.newCard.bornInDefault")));
const named = computed(() => ({ trigger: props.trigger ?? t("board.card.new"), title: props.title ?? t("board.card.new") }));
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="named.title" :trigger="named.trigger" :submit="t('board.newCard.submit')" :busy="busy" :error="error" :ready="can" data-test="board-new-card" @submit="$emit('submit')">
    <slot name="top" />
    <UFormField v-if="types.length > 1" :label="t('board.newCard.type')">
      <BaseSegmented :model-value="form.type" :options="types.map((ty, i) => ({ id: i === 0 ? '' : ty.id, label: ty.label }))" :label="t('board.newCard.type')" class="board-new-card__types" data-test="board-new-card-type" @update:model-value="(v) => set('type', v)" />
    </UFormField>
    <UFormField :label="t('board.newCard.brief')"><BaseComposer surface="card-brief" mode="form" :model-value="form.brief" :files="form.files" :placeholder="t('board.newCard.briefHint')" autofocus data-test="board-new-card-brief" @update:model-value="(v) => set('brief', v)" @update:files="(files) => (form = { ...form, files: files ?? [] })" @submit="can && $emit('submit')" /></UFormField>
    <UFormField :label="t('board.newCard.title')" :help="t('board.newCard.titleHelp', { where })"><UInput :model-value="form.title" class="field-wide" data-test="board-new-card-title" @update:model-value="(v) => set('title', v)" /></UFormField>
    <BaseAsk flat :title="t('board.newCard.ask')" :types="asked" :steps="steps" :form="form.ask" @update:form="(ask) => (form = { ...form, ask })" />
    <slot name="last" />
  </BaseFormDialog>
</template>
