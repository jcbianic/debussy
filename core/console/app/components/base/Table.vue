<script setup lang="ts" generic="R">
// A table: columns, a row per item. Each cell is filled by its column's `cell-<id>` slot (failing that, the raw value of the field of the same
// name). `rowAttrs` sets attributes on each row (data-test, a state for the theme); the component's attributes go to the <table>. A column that
// sorts (`sort`) has a clickable header that emits `sort`, and shows the current order (`sort` as a prop); `hint` explains a column's header, on hover, and `note` is a few words under it; `selectable` makes the rows clickable:
// a click emits `select` (a button or a link in a cell stops its own).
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
          <th v-for="c in columns" :key="c.id" scope="col" :class="c.class" :data-align="c.align" :aria-sort="ariaSort(c)" :title="c.hint">
            <button v-if="c.sort" type="button" class="table__sort" @click="emit('sort', c.sort)">
              {{ c.label }}<UIcon v-if="sorted(c)" :name="sort!.asc ? 'i-lucide-arrow-up' : 'i-lucide-arrow-down'" class="icon-s" />
            </button>
            <template v-else>{{ c.label }}</template>
            <small v-if="c.note" class="table__note">{{ c.note }}</small>
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="rowKey(row)" v-bind="attrsOf(row)" @click="selectable && emit('select', row)">
          <td v-for="c in columns" :key="c.id" :class="c.class" :data-align="c.align" :data-l="c.label || undefined"><slot :name="`cell-${c.id}`" :row="row">{{ raw(row, c.id) }}</slot></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
