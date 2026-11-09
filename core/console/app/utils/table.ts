// A BaseTable's columns: an identifier (which also names the `cell-<id>` slot), a header, an alignment, a theme class, and the order the
// header asks for when clicked (`sort`), if it sorts.
export interface TableColumn { id: string; label: string; align?: "end"; class?: string; sort?: string }
/** A table's order: a column's key, ascending or descending. */
export interface TableSort { key: string; asc: boolean }
