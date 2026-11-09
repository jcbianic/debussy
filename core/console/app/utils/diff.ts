// A diff, without Vue or Nuxt: the nature of a line, to tint it. Tested by `pnpm test`.

/** Addition, removal, hunk header (« @@ ») or context. */
export const diffKind = (line: string) => (line.startsWith("@@") ? "hunk" : line.startsWith("+") ? "add" : line.startsWith("-") ? "del" : "ctx");
