<script setup lang="ts" generic="R">
// Un tableau : des colonnes, une ligne par élément. Chaque cellule se remplit par le slot `cell-<id>` de sa colonne (à défaut, la
// valeur brute du champ du même nom). `rowAttrs` pose des attributs sur chaque ligne (data-test, un état pour le thème) ; les
// attributs du composant vont à la <table>. Une colonne qui trie (`sort`) a un en-tête cliquable qui émet `sort`, et montre l'ordre
// courant (`sort` en prop) ; `selectable` rend les lignes cliquables : un clic émet `select` (un bouton ou un lien d'une cellule arrête le sien).
defineOptions({ inheritAttrs: false });
const props = defineProps<{
  rows: readonly R[]; columns: readonly TableColumn[]; rowKey: (row: R) => string | number; rowAttrs?: (row: R) => Record<string, unknown>;
  sort?: TableSort; selectable?: boolean;
}>();
const emit = defineEmits<{ sort: [key: string]; select: [row: R] }>();
defineSlots<Record<`cell-${string}`, (p: { row: R }) => unknown>>();
const raw = (row: R, id: string) => (row as Record<string, unknown>)[id] ?? "";
const attrsOf = (row: R) => props.rowAttrs?.(row) ?? {};
const sorted = (c: TableColumn) => !!c.sort && props.sort?.key === c.sort;
const ariaSort = (c: TableColumn) => (!c.sort ? undefined : !sorted(c) ? "none" : props.sort!.asc ? "ascending" : "descending");
</script>

<template>
  <div class="table-wrap">
    <table class="table" :data-selectable="selectable || undefined" v-bind="$attrs">
      <thead>
        <tr>
          <th v-for="c in columns" :key="c.id" :class="c.class" :data-align="c.align" :aria-sort="ariaSort(c)">
            <button v-if="c.sort" type="button" class="table__sort" @click="emit('sort', c.sort)">
              {{ c.label }}<UIcon v-if="sorted(c)" :name="sort!.asc ? 'i-lucide-arrow-up' : 'i-lucide-arrow-down'" class="icon-s" />
            </button>
            <template v-else>{{ c.label }}</template>
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="rowKey(row)" v-bind="attrsOf(row)" @click="selectable && emit('select', row)">
          <td v-for="c in columns" :key="c.id" :class="c.class" :data-align="c.align"><slot :name="`cell-${c.id}`" :row="row">{{ raw(row, c.id) }}</slot></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
