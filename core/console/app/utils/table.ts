// Les colonnes d'un BaseTable : un identifiant (qui nomme aussi le slot `cell-<id>`), un en-tête, un alignement, une classe du thème, et
// l'ordre que l'en-tête demande quand on le clique (`sort`), s'il trie.
export interface TableColumn { id: string; label: string; align?: "end"; class?: string; sort?: string }
/** L'ordre d'un tableau : la clé d'une colonne, montant ou descendant. */
export interface TableSort { key: string; asc: boolean }
