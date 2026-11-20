<script setup lang="ts">
// The boards as a table: id, name with its look (its icon, on a tile of its colour), its states in order (or that its definition
// no longer reads), the last definition adopted; the instance's own board (`is_self`) wears the « self » capsule beside its name. The whole row leads to the board's configuration: a click emits `select` (the
// page navigates), and the id stays a link; each row's trash emits `remove` (the page opens the confirmation); the id has its copy button (`copy`, the page puts it on the clipboard).
import type { BoardView } from "../../utils/boards";
const { shortTime } = useFormat();
const { t } = useI18n();

defineProps<{ boards: BoardView[] }>();
const emit = defineEmits<{ select: [id: string]; remove: [id: string]; copy: [id: string] }>();
const columns = computed<TableColumn[]>(() => [
  { id: "id", label: t("board.table.board") }, { id: "name", label: t("board.table.name") }, { id: "states", label: t("board.table.states") }, { id: "updated", label: t("board.table.definition"), class: "num" }, { id: "actions", label: t("board.table.actions") },
]);
const rowAttrs = () => ({ "data-test": "board-row" });
</script>

<template>
  <BaseTable :rows="boards" :columns="columns" :row-key="(b) => b.id" :row-attrs="rowAttrs" selectable data-test="boards" @select="(b) => emit('select', b.id)">
    <template #cell-id="{ row }"><NuxtLink :to="boardConfigPath(row.id)" class="board-link" @click.stop>{{ row.id }}</NuxtLink><BaseCopyId :id="row.id" @copy="(id) => emit('copy', id)" /></template>
    <template #cell-name="{ row }"><span class="board-name"><BaseMark :icon="boardIcon(row)" :tint="row.color" />{{ row.name }}<BasePill v-if="row.is_self" outline data-test="board-self">{{ boardSelfTag }}</BasePill></span></template>
    <template #cell-states="{ row }">
      <span v-if="row.problem" class="board-states"><BasePill tone="bad" :title="row.problem" data-test="board-unreadable">{{ t('board.unreadableShort') }}</BasePill></span>
      <span v-else class="board-states">{{ row.states.map((s) => s.label).join(" → ") }}</span>
    </template>
    <template #cell-updated="{ row }">{{ shortTime(row.updated_at) }}</template>
    <template #cell-actions="{ row }"><UButton icon="i-lucide-trash-2" color="error" variant="ghost" size="xs" :aria-label="t('board.table.remove', { name: row.name })" :title="t('board.table.remove', { name: row.name })" data-test="board-remove-open" @click.stop="emit('remove', row.id)" /></template>
  </BaseTable>
</template>
