<script setup lang="ts" generic="R">
// Un tableau : des colonnes, une ligne par élément. Chaque cellule se remplit par le slot `cell-<id>` de sa colonne (à défaut, la
// valeur brute du champ du même nom). `rowAttrs` pose des attributs sur chaque ligne (data-test, un état pour le thème) ; les
// attributs du composant vont à la <table>.
defineOptions({ inheritAttrs: false });
const props = defineProps<{ rows: readonly R[]; columns: readonly TableColumn[]; rowKey: (row: R) => string | number; rowAttrs?: (row: R) => Record<string, unknown> }>();
defineSlots<Record<`cell-${string}`, (p: { row: R }) => unknown>>();
const raw = (row: R, id: string) => (row as Record<string, unknown>)[id] ?? "";
const attrsOf = (row: R) => props.rowAttrs?.(row) ?? {};
</script>

<template>
  <div class="table-wrap">
    <table class="table" v-bind="$attrs">
      <thead>
        <tr><th v-for="c in columns" :key="c.id" :class="c.class" :data-align="c.align">{{ c.label }}</th></tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="rowKey(row)" v-bind="attrsOf(row)">
          <td v-for="c in columns" :key="c.id" :class="c.class" :data-align="c.align"><slot :name="`cell-${c.id}`" :row="row">{{ raw(row, c.id) }}</slot></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
