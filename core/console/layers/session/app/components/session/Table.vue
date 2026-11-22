<script setup lang="ts">
// The sessions as a table: status, name, thread, folder · model, cost, start · duration (the whole ID is in the rail's preview). As a tree, a sub-session sits under its
// owner session, shifted one notch (the status pill with the name); a session that has sub-sessions unfolds and folds, and folded it says how many. Flat (a search, a
// status), a sub-session says whose it is under its name. The headers sort; clicking a row chooses it (`selected`). The duration of a session that runs goes on until
// `now`.
import type { SessionRow, SortKey } from "../../utils/sessions";
const { shortTime } = useFormat();

const props = defineProps<{ rows: SessionRow[]; now: number; sort: TableSort; tree: boolean; selected?: string }>();
const emit = defineEmits<{ sort: [key: SortKey]; toggle: [id: string]; select: [id: string] }>();
const { t } = useI18n();
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "status", label: t("session.table.status"), sort: "status" }, { id: "name", label: t("session.table.name"), sort: "name" },
  { id: "thread", label: t("session.table.thread") }, { id: "cwd", label: t("session.table.cwd"), class: "sess-cwd" },
  { id: "cost", label: t("session.table.cost"), align: "end", class: "num", sort: "cost" }, { id: "started", label: t("session.table.started"), class: "num sess-when", sort: "started" },
]);
const { duration } = useFormat();
const rowAttrs = (r: SessionRow) => ({
  "data-test": "session-row", "data-dim": r.session.archived || undefined, "data-depth": r.depth || undefined, "data-selected": r.session.id === props.selected || undefined,
});
</script>

<template>
  <BaseTable :rows="rows" :columns="COLUMNS" :row-key="(r) => r.session.id" :row-attrs="rowAttrs" :sort="sort" selectable class="sess-table" data-test="sessions"
             @sort="(k) => emit('sort', k as SortKey)" @select="(r) => emit('select', r.session.id)">
    <template #cell-status="{ row }"><SessionStatus :status="row.session.status" :pending="row.session.pending" /></template>
    <template #cell-name="{ row }">
      <span class="sess-tree">
        <button v-if="tree && row.session.sub_sessions" type="button" class="sess-tree__fold" :aria-expanded="row.open" :aria-label="row.open ? t('session.table.fold') : t('session.table.unfold')"
                data-test="fold" @click.stop="emit('toggle', row.session.id)">
          <UIcon :name="row.open ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="icon-m" />
        </button>
        <span v-else class="sess-tree__leaf" />
        <SessionLink :session="row.session" @click.stop />
        <small v-if="tree && row.session.sub_sessions && !row.open" class="sess-tree__count" data-test="sub-sessions" :title="t('session.table.subs', { n: row.session.sub_sessions })">{{ row.session.sub_sessions }}</small>
      </span>
      <small v-if="row.ownerSession" class="sess-tag">{{ t('session.table.subOf', { name: row.ownerSession }) }}</small>
    </template>
    <template #cell-thread="{ row }">{{ row.session.thread || "—" }}</template>
    <template #cell-cwd="{ row }"><span :title="row.session.cwd">{{ row.session.cwd || "—" }}</span><small>{{ sessionModel(row.session, $t("session.fact.modelUndeclared")) }}</small></template>
    <template #cell-cost="{ row }">{{ usd(row.session.cost_usd) }}</template>
    <template #cell-started="{ row }">{{ shortTime(row.session.started_at) }}<small data-test="duration">{{ duration(row.session.started_at, row.session.ended_at, now) }}</small></template>
  </BaseTable>
</template>
