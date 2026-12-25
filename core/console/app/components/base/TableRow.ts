// A row of `<BaseTable>`, a component of its own: a slice of a long table (utils/fromTop.ts) draws its rows alone, and a read that changed one row draws that one.
// Its cells are the slots of its table, handed down as they are.
import { h, renderSlot, toDisplayString, type FunctionalComponent, type Slots } from "vue";
import type { TableColumn } from "../../utils/table.ts";

const TableRow: FunctionalComponent<{ row: object; columns: readonly TableColumn[]; cells: Slots }, { pick: [row: object] }> = ({ row, columns, cells }, { emit }) =>
  h("tr", { onClick: () => emit("pick", row) }, columns.map((c) => h("td", { key: c.id, class: c.class, "data-align": c.align, "data-l": c.label || undefined }, [
    renderSlot(cells, `cell-${c.id}`, { row }, () => [toDisplayString((row as Record<string, unknown>)[c.id])]),
  ])));
TableRow.props = ["row", "columns", "cells"];
TableRow.emits = ["pick"];

export default TableRow;
