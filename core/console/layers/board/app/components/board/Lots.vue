<script setup lang="ts">
// declared on this machine, kept by the ledger, never by its file; the open lots first, those put away (landed or abandoned) wait under a fold, to be read or reopened (card 647)
import type { BoardLot, BoardLotForm } from "../../utils/boardLots";

const props = defineProps<{ board: string; lots: readonly BoardLot[]; busy: boolean; failure: string }>();
const { t } = useI18n();
const label = useLabel();
const form = defineModel<BoardLotForm>("form", { required: true });
const emit = defineEmits<{ set: []; land: [name: string]; reopen: [name: string]; remove: [name: string] }>();
const open = computed(() => props.lots.filter((l) => l.state === "open"));
const filed = computed(() => props.lots.filter((l) => l.state !== "open"));
const columns = computed<TableColumn[]>(() => [{ id: "name", label: t("board.lots.col.name") }, { id: "goal", label: t("board.lots.col.goal") }, { id: "cards", label: t("board.lots.col.cards"), align: "end" }, { id: "actions", label: "", align: "end" }]);
const filedColumns = computed<TableColumn[]>(() => [...columns.value.slice(0, -1), { id: "state", label: t("board.lots.col.state") }, ...columns.value.slice(-1)]);
const attrs = (l: BoardLot) => ({ "data-test": `board-lot-${l.name}` });
const adding = ref(false);   // this form renames nothing (a lot is renamed from its page, ADR 0123 D1): its name stays as it is until the form is emptied
const changing = ref(false);
watch(() => form.value.name, (n) => { if (!n) changing.value = false; });
// a taken name would rewrite the goal of the lot that bears it, unseen under the fold: « Changer l'objectif » alone aims at it
const taken = computed(() => (changing.value ? undefined : boardLotNamed(props.lots, form.value.name)));
const submit = () => { if (form.value.name.trim() && !taken.value) emit("set"); };
// The row clicked leaves its table: once the change is read (a refusal moves nothing), a landed lot's focus goes to the fold, whose number lights up, a reopened one's to its « Atterrir ».
const root = useTemplateRef<HTMLElement>("root");
const sent = ref<{ name: string; gesture: "land" | "reopen" } | null>(null);
const filing = ref(false);
const act = (gesture: "land" | "reopen", name: string) => {
  sent.value = { name, gesture };
  filing.value = false;
  if (gesture === "land") emit("land", name); else emit("reopen", name);
};
watch(() => props.busy, async (busy) => {
  const done = sent.value;
  if (busy || !done) return;
  sent.value = null;
  const lands = done.gesture === "land";
  if ((props.lots.find((l) => l.name === done.name)?.state === "open") === lands) return;
  filing.value = lands;
  await nextTick();
  if (lands) root.value?.querySelector<HTMLElement>("[data-test=board-lots-filed] summary")?.focus();
  else [...(root.value?.querySelectorAll<HTMLElement>("[data-test=board-lot-land]") ?? [])].find((b) => b.dataset.lot === done.name)?.focus();
});
</script>

<template>
  <section ref="root" class="board-lots" data-test="board-lots">
    <header class="board-lots__head">
      <h2>{{ t('board.lots.title') }}</h2>
      <p>{{ t('board.lots.hint') }}</p>
    </header>
    <template v-if="open.length">
      <BaseTable :rows="open" :columns="columns" :row-key="(l) => l.name" :row-attrs="attrs" data-test="board-lots-open">
        <template #cell-name="{ row }"><NuxtLink :to="boardLotPath(board, row.name)" class="board-lots__name" data-test="board-lot-open"><b>{{ row.name }}</b></NuxtLink></template>
        <template #cell-goal="{ row }">{{ row.goal }}</template>
        <template #cell-cards="{ row }"><span data-test="board-lot-cards">{{ row.cards }}</span></template>
        <template #cell-actions="{ row }">
          <span class="board-lots__actions">
            <button type="button" data-test="board-lot-goal" @click="form = boardLotForm(row); changing = true; adding = true">{{ t('board.lots.goal') }}</button>
            <button type="button" :disabled="busy" :data-lot="row.name" data-test="board-lot-land" @click="act('land', row.name)">{{ t('board.lots.land') }}</button>
            <button v-if="row.cards === 0" type="button" :disabled="busy" data-test="board-lot-remove" @click="$emit('remove', row.name)">{{ t('board.lots.remove') }}</button>
          </span>
        </template>
      </BaseTable>
      <p class="board-lots__note board-lots__files" data-test="board-lots-files"><UIcon name="i-lucide-archive" class="icon-s" /><span>{{ t('board.lots.files') }}</span></p>
    </template>
    <p v-else class="board-none" data-test="board-lots-none">{{ lots.length ? t('board.lotStrip.none') : t('board.lots.none') }}</p>
    <details class="board-lots__fold" data-test="board-lot-add-fold" :open="adding" @toggle="adding = ($event.target as HTMLDetailsElement).open">
      <summary>{{ t('board.lots.add') }}</summary>
      <form class="board-lots__add" @submit.prevent="submit">
        <UInput :model-value="form.name" size="sm" :placeholder="t('board.lots.namePlaceholder')" :aria-label="t('board.lots.nameLabel')" maxlength="40" :disabled="changing" data-test="board-lot-name" @update:model-value="(v) => (form = { ...form, name: String(v) })" />
        <BaseComposer :model-value="form.goal" surface="capture" mode="form" optional :placeholder="t('board.lots.goalPlaceholder')" :aria-label="t('board.lots.goalLabel')" data-test="board-lot-goal-text" @update:model-value="(v) => (form = { ...form, goal: v })" @submit="submit" />
        <UButton type="submit" size="sm" :label="t('board.lots.set')" :loading="busy" :disabled="!form.name.trim() || !!taken" data-test="board-lot-set" />
        <BoardLotTaken v-if="taken" :lot="taken" data-test="board-lot-taken" />
      </form>
      <p class="board-lots__note">{{ t('board.lots.note') }}</p>
    </details>
    <details v-if="filed.length" class="board-lots__fold board-lots__archive" data-test="board-lots-filed" :data-new="filing ? '' : undefined">
      <summary>{{ t('board.lots.filed') }} <b class="num">({{ filed.length }})</b></summary>
      <BaseTable :rows="filed" :columns="filedColumns" :row-key="(l) => l.name" :row-attrs="attrs">
        <template #cell-name="{ row }"><NuxtLink :to="boardLotPath(board, row.name)" class="board-lots__name" data-test="board-lot-open"><b>{{ row.name }}</b></NuxtLink></template>
        <template #cell-goal="{ row }">{{ row.goal }}</template>
        <template #cell-cards="{ row }"><span data-test="board-lot-cards">{{ row.cards }}</span></template>
        <template #cell-state="{ row }"><span class="board-lots__state"><UIcon :name="row.state === 'abandoned' ? 'i-lucide-flag-off' : 'i-lucide-flag'" class="icon-s" />{{ boardLotWord(row.state, { label }) }}</span></template>
        <template #cell-actions="{ row }">
          <span class="board-lots__actions">
            <button type="button" :disabled="busy" :aria-label="t('board.lots.reopenLot', { name: row.name })" data-test="board-lot-reopen" @click="act('reopen', row.name)">{{ t('board.lotPage.reopen') }}</button>
          </span>
        </template>
      </BaseTable>
    </details>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-lot-error">{{ failure }}</BaseNotice>
  </section>
</template>
