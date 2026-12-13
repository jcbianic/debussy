<script setup lang="ts">
// The boards as a table: name with its look (its icon, on a tile of its colour), its states in order (or that its definition
// no longer reads), the last definition adopted; the instance's own board (`is_self`) wears the « self » capsule beside its name. The whole row leads to the board's configuration: a click emits `select` (the
// page navigates), and the name is a link; a paused board wears an amber capsule (stopped for all); « Dans ma barre » is the Director's own choice, « Affiché | Masqué » (`bar`, the page acts), never a dimmed row; each row's trash emits `remove` (the page opens the confirmation); the id is not shown, its copy is in the row's « ⋯ » menu (`copy`, the page puts it on the clipboard).
import type { ListedBoard } from "../../utils/boards";
const { shortTime } = useFormat();
const { t } = useI18n();

defineProps<{ boards: ListedBoard[]; busy?: boolean }>();
const emit = defineEmits<{ select: [id: string]; remove: [id: string]; copy: [id: string]; bar: [id: string, shown: boolean] }>();
const barOptions = (b: ListedBoard) => [
  { id: "shown", label: t("board.table.shown"), icon: "i-lucide-eye", hint: t("board.table.show", { name: b.name }) },
  { id: "hidden", label: t("board.table.hidden"), icon: "i-lucide-eye-off", hint: t("board.table.hide", { name: b.name }) },
];
const columns = computed<TableColumn[]>(() => [
  { id: "name", label: t("board.table.board") }, { id: "states", label: t("board.table.states") }, { id: "updated", label: t("board.table.definition"), class: "num" }, { id: "bar", label: t("board.table.bar"), note: t("board.table.barHint") }, { id: "actions", label: t("board.table.actions") },
]);
const rowAttrs = () => ({ "data-test": "board-row" });
</script>

<template>
  <BaseTable :rows="boards" :columns="columns" :row-key="(b) => b.id" :row-attrs="rowAttrs" selectable data-test="boards" @select="(b) => emit('select', b.id)">
    <template #cell-name="{ row }"><span class="board-name"><BaseMark :icon="boardIcon(row)" :tint="row.color" /><NuxtLink :to="boardConfigPath(row.id)" class="board-link" @click.stop>{{ row.name }}</NuxtLink><BasePill v-if="row.is_self" outline data-test="board-self">{{ boardSelfTag }}</BasePill><BasePill v-if="row.paused && !row.problem" tone="warn" :title="t('board.table.pausedHint')" data-test="board-paused"><UIcon name="i-lucide-pause" class="icon-s" />{{ t('board.table.paused') }}</BasePill></span></template>
    <template #cell-states="{ row }">
      <span v-if="row.problem" class="board-states"><BasePill tone="bad" :title="row.problem" data-test="board-unreadable">{{ t('board.unreadableShort') }}</BasePill></span>
      <span v-else class="board-states">{{ row.states.map((s) => s.label).join(" → ") }}</span>
    </template>
    <template #cell-updated="{ row }">{{ shortTime(row.updated_at) }}</template>
    <template #cell-bar="{ row }"><span @click.stop><BaseSegmented :model-value="row.hidden ? 'hidden' : 'shown'" :options="barOptions(row)" :label="t('board.table.bar') + ' : ' + row.name" :busy="busy" data-test="board-bar" @update:model-value="(v) => emit('bar', row.id, v === 'shown')" /></span></template>
    <template #cell-actions="{ row }"><span class="board-actions" @click.stop><BoardMore :editable="false" :configurable="false" :to="boardConfigPath(row.id)" @copy="emit('copy', row.id)" /><UButton icon="i-lucide-trash-2" color="error" variant="ghost" size="xs" :aria-label="t('board.table.remove', { name: row.name })" :title="t('board.table.remove', { name: row.name })" data-test="board-remove-open" @click.stop="emit('remove', row.id)" /></span></template>
  </BaseTable>
</template>
