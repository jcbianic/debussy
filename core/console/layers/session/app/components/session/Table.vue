<script setup lang="ts">
// Les sessions en tableau : statut, nom, fil, dossier · modèle, coût, départ · durée (l'ID entier est dans l'aperçu du rail). En arbre, une session créée par une autre est rangée
// sous sa mère, décalée d'un cran (la pastille de statut avec le nom) ; une mère se déplie et se replie, et repliée elle dit combien elle en a
// créé. À plat (une recherche, un statut), une session créée par une autre le dit sous son nom. Les en-têtes trient ; cliquer une ligne la
// choisit (`selected`). La durée d'une session qui tourne court jusqu'à `now`.
import type { SessionRow, SortKey } from "../../utils/sessions";

const props = defineProps<{ rows: SessionRow[]; now: number; sort: TableSort; tree: boolean; selected?: string }>();
const emit = defineEmits<{ sort: [key: SortKey]; toggle: [id: string]; select: [id: string] }>();
const COLUMNS: TableColumn[] = [
  { id: "status", label: "Statut", sort: "status" }, { id: "name", label: "Nom", sort: "name" },
  { id: "thread", label: "Fil" }, { id: "cwd", label: "Dossier · modèle", class: "sess-cwd" },
  { id: "cost", label: "Coût", align: "end", class: "num", sort: "cost" }, { id: "started", label: "Démarrée", class: "num sess-when", sort: "started" },
];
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
        <button v-if="tree && row.session.children" type="button" class="sess-tree__fold" :aria-expanded="row.open" :aria-label="row.open ? 'Replier' : 'Déplier'"
                data-test="fold" @click.stop="emit('toggle', row.session.id)">
          <UIcon :name="row.open ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="icon-m" />
        </button>
        <span v-else class="sess-tree__leaf" />
        <SessionLink :session="row.session" @click.stop />
        <small v-if="tree && row.session.children && !row.open" class="sess-tree__count" data-test="children" :title="`${row.session.children} session(s) créée(s)`">{{ row.session.children }}</small>
      </span>
      <small v-if="row.mother" class="sess-tag">créée par {{ row.mother }}</small>
    </template>
    <template #cell-thread="{ row }">{{ row.session.thread || "—" }}</template>
    <template #cell-cwd="{ row }"><span :title="row.session.cwd">{{ row.session.cwd || "—" }}</span><small>{{ modelLabel(row.session) }}</small></template>
    <template #cell-cost="{ row }">{{ usd(row.session.cost_usd) }}</template>
    <template #cell-started="{ row }">{{ shortTime(row.session.started_at) }}<small data-test="duration">{{ duration(row.session.started_at, row.session.ended_at, now) }}</small></template>
  </BaseTable>
</template>
