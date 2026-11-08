// Un diff, sans Vue ni Nuxt : la nature d'une ligne, pour la teinter. Testé par `pnpm test`.

/** Ajout, retrait, en-tête de bloc (« @@ ») ou contexte. */
export const diffKind = (line: string) => (line.startsWith("@@") ? "hunk" : line.startsWith("+") ? "add" : line.startsWith("-") ? "del" : "ctx");
