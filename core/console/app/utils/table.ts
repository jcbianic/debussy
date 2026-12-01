// A BaseTable's columns: an identifier (which also names the `cell-<id>` slot), a header, an alignment, a theme class, and the order the
// header asks for when clicked (`sort`), if it sorts, what it means (`hint`, read on the header) and a few words drawn under it (`note`).
export interface TableColumn { id: string; label: string; align?: "end"; class?: string; sort?: string; hint?: string; note?: string }
/** A table's order: a column's key, ascending or descending. */
export interface TableSort { key: string; asc: boolean }
