<script setup lang="ts">
// the duration of a session that runs goes on until `now`
import type { SessionRow, SortKey } from "../../utils/sessions";
import type { Owners } from "~/utils/owner";
const { shortTime, usd } = useFormat();

const props = defineProps<{ rows: SessionRow[]; now: number; sort: TableSort; tree: boolean; selected?: string; owners?: Owners }>();
const emit = defineEmits<{ sort: [key: SortKey]; toggle: [id: string]; select: [id: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const COLUMNS = computed<TableColumn[]>(() => [
  { id: "status", label: t("session.table.status"), class: "sess-status", sort: "status" }, { id: "name", label: t("session.table.name"), class: "sess-name", sort: "name" },
  { id: "cost", label: t("session.table.cost"), align: "end", class: "num sess-cost", sort: "cost" }, { id: "started", label: t("session.table.started"), class: "num sess-when", sort: "started" },
  { id: "for", label: t("session.table.for"), class: "sess-for" },
  ...(props.rows.some((r) => r.session.thread) ? [{ id: "thread", label: t("session.table.thread"), class: "sess-thread" }] : []),
]);
const forWhat = (r: SessionRow) => sessionFor(r.session, props.owners ?? {}, tongue.value);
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
      <small v-if="row.session.for_name" class="sess-tag" data-test="session-asked">{{ t('session.table.asked', { name: row.session.for_name }) }}</small>
      <small v-if="row.ownerSession" class="sess-tag">{{ t('session.table.subOf', { name: row.ownerSession }) }}</small>
    </template>
    <template #cell-thread="{ row }">{{ row.session.thread || "—" }}</template>
    <template #cell-for="{ row }">
      <span data-test="session-for" :title="row.session.cwd || undefined">
        <NuxtLink v-if="forWhat(row)?.to" :to="forWhat(row)?.to" class="sess-for__link" @click.stop>{{ forWhat(row)?.label }}</NuxtLink>
        <template v-else>{{ forWhat(row)?.label ?? "—" }}</template>
      </span>
      <small>{{ sessionModel(row.session, $t("session.fact.modelUndeclared")) }}</small>
    </template>
    <template #cell-cost="{ row }">{{ usd(row.session.cost_usd) }}</template>
    <template #cell-started="{ row }">{{ shortTime(row.session.started_at) }}<small data-test="duration">{{ duration(row.session.started_at, row.session.ended_at, now) }}</small></template>
  </BaseTable>
</template>
