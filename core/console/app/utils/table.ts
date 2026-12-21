export interface TableColumn { id: string; label: string; align?: "end"; class?: string; sort?: string; hint?: string; note?: string }
export interface TableSort { key: string; asc: boolean }
