<script setup lang="ts">
// The board's lots (card 568, ADR 0123), declared on this machine (kept by the ledger, never by its file): a table of them, each with its goal and its state,
// and under it the form that declares one (its name, its goal in the Director's own words) or changes the goal of one its « Changer l'objectif » fills.
// An open lot is landed by the Director; an empty one is removed; a landed one is only read. Presenter: the page holds the form (v-model:form) and acts.
import type { BoardLot, BoardLotForm } from "../../utils/boardLots";

defineProps<{ board: string; lots: readonly BoardLot[]; busy: boolean; failure: string }>();
const { t } = useI18n();
const form = defineModel<BoardLotForm>("form", { required: true });
defineEmits<{ set: []; land: [name: string]; remove: [name: string] }>();
const columns = computed<TableColumn[]>(() => [{ id: "name", label: t("board.lots.col.name") }, { id: "goal", label: t("board.lots.col.goal") }, { id: "cards", label: t("board.lots.col.cards"), align: "end" }, { id: "state", label: t("board.lots.col.state") }, { id: "actions", label: "", align: "end" }]);
const adding = ref(false);   // the form is folded until asked for
const changing = ref(false);   // « Changer l'objectif » filled it: a lot is never renamed (ADR 0123, D1), so its name stays as it is until the form is emptied
watch(() => form.value.name, (n) => { if (!n) changing.value = false; });
</script>

<template>
  <section class="board-lots" data-test="board-lots">
    <header class="board-lots__head">
      <h2>{{ t('board.lots.title') }}</h2>
      <p>{{ t('board.lots.hint') }}</p>
    </header>
    <BaseTable v-if="lots.length" :rows="[...lots]" :columns="columns" :row-key="(l) => l.name" :row-attrs="(l) => ({ 'data-test': `board-lot-${l.name}` })">
      <template #cell-name="{ row }"><NuxtLink :to="boardLotPath(board, row.name)" class="board-lots__name" data-test="board-lot-open"><b>{{ row.name }}</b></NuxtLink></template>
      <template #cell-goal="{ row }">{{ row.goal }}</template>
      <template #cell-cards="{ row }"><span data-test="board-lot-cards">{{ row.cards }}</span></template>
      <template #cell-state="{ row }"><span :class="row.state === 'open' ? 'board-lots__open' : 'board-lots__landed'">{{ row.state === 'open' ? t('board.lots.state.open') : t('board.lots.state.landed') }}</span></template>
      <template #cell-actions="{ row }">
        <span v-if="row.state === 'open'" class="board-lots__actions">
          <button type="button" data-test="board-lot-goal" @click="form = boardLotForm(row); changing = true; adding = true">{{ t('board.lots.goal') }}</button>
          <button type="button" :disabled="busy" data-test="board-lot-land" @click="$emit('land', row.name)">{{ t('board.lots.land') }}</button>
          <button v-if="row.cards === 0" type="button" :disabled="busy" data-test="board-lot-remove" @click="$emit('remove', row.name)">{{ t('board.lots.remove') }}</button>
        </span>
      </template>
    </BaseTable>
    <p v-else class="board-none" data-test="board-lots-none">{{ t('board.lots.none') }}</p>
    <details class="board-lots__fold" data-test="board-lot-add-fold" :open="adding" @toggle="adding = ($event.target as HTMLDetailsElement).open">
      <summary>{{ t('board.lots.add') }}</summary>
      <form class="board-lots__add" @submit.prevent="$emit('set')">
        <UInput :model-value="form.name" size="sm" :placeholder="t('board.lots.namePlaceholder')" :aria-label="t('board.lots.nameLabel')" maxlength="40" :disabled="changing" data-test="board-lot-name" @update:model-value="(v) => (form = { ...form, name: String(v) })" />
        <BaseComposer :model-value="form.goal" surface="capture" mode="form" optional :placeholder="t('board.lots.goalPlaceholder')" :aria-label="t('board.lots.goalLabel')" data-test="board-lot-goal-text" @update:model-value="(v) => (form = { ...form, goal: v })" @submit="$emit('set')" />
        <UButton type="submit" size="sm" :label="t('board.lots.set')" :loading="busy" :disabled="!form.name.trim()" data-test="board-lot-set" />
      </form>
      <p class="board-lots__note">{{ t('board.lots.note') }}</p>
    </details>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-lot-error">{{ failure }}</BaseNotice>
  </section>
</template>
