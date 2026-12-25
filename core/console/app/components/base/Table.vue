<script setup lang="ts" generic="R extends object">
import BaseTableRow from "./TableRow.ts";

defineOptions({ inheritAttrs: false });
const props = defineProps<{
  rows: readonly R[]; columns: readonly TableColumn[]; rowKey: (row: R) => string | number; rowAttrs?: (row: R) => Record<string, unknown>;
  sort?: TableSort; selectable?: boolean; more?: boolean;
}>();   // `more`: there are rows after those given, which `further` asks for as the reader nears the last
const emit = defineEmits<{ sort: [key: string]; select: [row: R]; further: [] }>();
defineSlots<Record<`cell-${string}`, (p: { row: R }) => unknown>>();
const attrsOf = (row: R) => props.rowAttrs?.(row) ?? {};
const pick = (row: object) => { if (props.selectable) emit("select", row as R); };
const drawn = fromTop(() => props.rows.length, { first: 50 });   // the rows whose cells set the columns (`.table`, base.css): those that come below move nothing
const shown = computed(() => (drawn.value < props.rows.length ? props.rows.slice(0, drawn.value) : props.rows));
const body = useTemplateRef<HTMLElement>("body");
watchPostEffect((over) => {
  const last = props.more && drawn.value === props.rows.length ? body.value?.lastElementChild : null;
  if (last) over(whenNear(last, () => emit("further")));
});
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
      <tbody ref="body">
        <BaseTableRow v-for="row in shown" :key="rowKey(row)" :row="row" :columns="columns" :cells="$slots" v-bind="attrsOf(row)" @pick="pick" />
      </tbody>
    </table>
  </div>
</template>
