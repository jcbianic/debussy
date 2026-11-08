// Les colonnes d'un BaseTable : un identifiant (qui nomme aussi le slot `cell-<id>`), un en-tête, un alignement, une classe du thème.
export interface TableColumn { id: string; label: string; align?: "end"; class?: string }
