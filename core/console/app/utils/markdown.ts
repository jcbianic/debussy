// Markdown as an agent writes it (headings, paragraphs, lists, code, tables, quotes, emphasis, links), read into a tree that BaseMarkdown
// draws as elements: never HTML text, so nothing in it can run. What it does not know stays text. Without Vue or Nuxt; tested by
// `pnpm test`.

export type MdInline =
  | { kind: "text"; text: string }
  | { kind: "code"; text: string }
  | { kind: "br" }
  | { kind: "strong"; children: MdInline[] }
  | { kind: "em"; children: MdInline[] }
  | { kind: "link"; href: string; children: MdInline[] };

/** One entry of a document's outline: a section's id and title, the sections of the next level under it. */
export interface MdOutlineEntry { id: string; text: string; /** the line of its heading */ from: number; under: MdOutlineEntry[] }

/** The lines of the text a block or an item takes, numbered from 1, both ends included: what a comment's `line` and `end_line` count. */
export interface MdSpan { from: number; to: number }

export interface MdList extends MdSpan { kind: "list"; ordered: boolean; start: number; items: MdItem[] }
/** An item's span is its own lines (its continuation lines too), not its sub-items'. */
export interface MdItem extends MdSpan { inline: MdInline[]; sub: MdList | null; code?: { lang: string; text: string }[] }

export type MdBlock =
  | ({ kind: "heading"; level: number; id: string; inline: MdInline[] } & MdSpan)
  | ({ kind: "paragraph"; inline: MdInline[] } & MdSpan)
  | ({ kind: "code"; lang: string; text: string } & MdSpan)
  | ({ kind: "quote"; inline: MdInline[] } & MdSpan)
  | ({ kind: "table"; head: MdInline[][]; rows: MdInline[][][] } & MdSpan)
  | ({ kind: "rule" } & MdSpan)
  | MdList;

const FENCE = /^\s*(`{3,}|~{3,})\s*([\w+-]*)/;
const HEADING = /^\s{0,3}(#{1,6})\s+(.*?)(\s+#+)?\s*$/;
const RULE = /^\s{0,3}([-*_])(\s*\1){2,}\s*$/;
const QUOTE = /^\s{0,3}>\s?(.*)$/;
const ITEM = /^(\s*)([-*+]|(\d{1,9})[.)])\s+(.*)$/;
const DIVIDER = /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/;
const ESCAPED = /[\\`*_[\]()#+\-.!|>~]/;
const WORD = /[\p{L}\p{N}]/u;
const SAFE = /^(https?:\/\/|mailto:)/i;

/** What a heading says, marks off, code kept. */
const plain = (nodes: MdInline[]): string => nodes.map((n) => (n.kind === "text" || n.kind === "code" ? n.text : n.kind === "br" ? " " : plain(n.children))).join("");

/** A title as an id: no accent, lowercase, anything but a letter or a digit one dash (as GitHub writes a fragment), `md-` first. */
const slug = (s: string) => `md-${s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "section"}`;

/** A fragment as written, its percent-escapes read (one that does not read stays as it is). */
const decoded = (s: string) => { try { return decodeURIComponent(s); } catch { return s; } };

/** The inline marks of one line: code spans, strong, emphasis (an underscore only at a word's edge), links, bare web addresses. */
export function parseInline(s: string): MdInline[] {
  const out: MdInline[] = [];
  let text = "";
  const push = (node: MdInline) => {
    if (text) out.push({ kind: "text", text });
    text = "";
    out.push(node);
  };
  const edge = (at: number) => at < 0 || at >= s.length || !WORD.test(s[at]!);
  let i = 0;
  while (i < s.length) {
    const rest = s.slice(i);
    let m: RegExpExecArray | null;
    if (s[i] === "\\" && ESCAPED.test(s[i + 1] ?? "")) {
      text += s[i + 1];
      i += 2;
    } else if ((m = /^(`+)([\s\S]*?[^`])\1(?!`)/.exec(rest))) {
      push({ kind: "code", text: m[2]!.replace(/^ (.+) $/, "$1") });
      i += m[0].length;
    } else if ((m = /^(\*\*|__)(?=\S)([\s\S]*?\S)\1/.exec(rest)) && (m[1] === "**" || (edge(i - 1) && edge(i + m[0].length)))) {
      push({ kind: "strong", children: parseInline(m[2]!) });
      i += m[0].length;
    } else if ((m = /^([*_])(?=[^\s*_])([\s\S]*?[^\s\\])\1/.exec(rest)) && (m[1] === "*" || (edge(i - 1) && edge(i + m[0].length)))) {
      push({ kind: "em", children: parseInline(m[2]!) });
      i += m[0].length;
    } else if ((m = /^\[([^\]]+)\]\(([^()\s]*(?:\([^()\s]*\)[^()\s]*)*)\)/.exec(rest))) {
      const frag = m[2]!.startsWith("#") ? decoded(m[2]!.slice(1)) : "";
      if (SAFE.test(m[2]!)) push({ kind: "link", href: m[2]!, children: parseInline(m[1]!) });
      else if (frag) push({ kind: "link", href: `#${slug(frag)}`, children: parseInline(m[1]!) });
      else text += m[1];
      i += m[0].length;
    } else if (edge(i - 1) && (m = /^https?:\/\/[^\s<>]+/.exec(rest))) {
      const href = m[0].replace(/[.,;:!?'"»)\]]+$/, "");
      push({ kind: "link", href, children: [{ kind: "text", text: href }] });
      i += href.length;
    } else {
      text += s[i];
      i += 1;
    }
  }
  if (text) out.push({ kind: "text", text });
  return out;
}

/** Lines that read as one: each one's marks, a line break between them. */
const joined = (lines: string[]): MdInline[] => lines.flatMap((l, k) => (k ? [{ kind: "br" } as const, ...parseInline(l)] : parseInline(l)));

/** A table row's cells, without the pipes at its edges. */
const cells = (row: string) => row.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => parseInline(c.trim()));

const listOf = (m: RegExpExecArray, at: number): MdList => ({ kind: "list", ordered: m[3] !== undefined, start: Number(m[3] ?? 1), items: [], from: at + 1, to: at + 1 });
const itemAt = (text: string, at: number): MdItem => ({ inline: parseInline(text), sub: null, from: at + 1, to: at + 1 });

/** The list that starts at line `start`: its items, an indented item under the one before (one level), a blank line between items
 * kept (or between an item and its fence), an indented line the rest of its item, an indented fence its code (blank lines and item-like lines included). Returns it and the line after it. */
function parseList(lines: string[], start: number): [MdList, number] {
  const first = ITEM.exec(lines[start]!)!;
  const base = first[1]!.length;
  const list = listOf(first, start);
  let i = start;
  while (i < lines.length) {
    const line = lines[i]!;
    const m = ITEM.exec(line);
    const last = list.items[list.items.length - 1];
    if (m && m[1]!.length > base + 1 && last) {
      last.sub ??= listOf(m, i);
      last.sub.items.push(itemAt(m[4]!, i));
      last.sub.to = i + 1;
    } else if (m && (m[3] !== undefined) === list.ordered) list.items.push(itemAt(m[4]!, i));
    else if (m) break;
    else if (!line.trim()) {
      let j = i;
      while (j < lines.length && !lines[j]!.trim()) j++;
      const fenced = j < lines.length && !!last && /^\s/.test(lines[j]!) && FENCE.test(lines[j]!);   // an indented fence after the blank line is still the item's
      if (j === lines.length || (!fenced && (!ITEM.test(lines[j]!) || ITEM.exec(lines[j]!)![1]!.length < base))) break;
      i = j;
      continue;
    } else if (/^\s/.test(line) && last && FENCE.test(line)) {
      const open = FENCE.exec(line)!;
      const indent = /^\s*/.exec(line)![0].length;
      const code: string[] = [];
      while (++i < lines.length && !closes(lines[i]!, open[1]!)) code.push(lines[i]!.replace(new RegExp(`^\\s{0,${indent}}`), ""));
      const item = last.sub?.items[last.sub.items.length - 1] ?? last;
      (item.code ??= []).push({ lang: open[2] ?? "", text: code.join("\n") });
      item.to = Math.min(i, lines.length - 1) + 1;
    } else if (/^\s/.test(line) && last) {
      const item = last.sub?.items[last.sub.items.length - 1] ?? last;
      item.inline.push({ kind: "br" }, ...parseInline(line.trim()));
      item.to = i + 1;
    } else break;
    list.to = Math.max(list.to, i + 1);
    i++;
  }
  return [list, i];
}

/** Whether `line` closes a fence opened by `open` (its marks): the same mark, repeated at least as many times, and nothing else. */
const closes = (line: string, open: string) => new RegExp(`^${open[0] === "`" ? "`" : "~"}{${open.length},}$`).test(line.trim());

/** A text's blocks, in order. */
export function parseMarkdown(source: string): MdBlock[] {
  const lines = source.replace(/\r\n?/g, "\n").split("\n");
  const blocks: MdBlock[] = [];
  const taken = new Set<string>();
  /** The id of a heading: its slug, and `-1`, `-2`… after it while another heading has it. */
  const idOf = (title: string) => {
    const base = slug(title);
    let id = base;
    for (let n = 1; taken.has(id); n++) id = `${base}-${n}`;
    taken.add(id);
    return id;
  };
  let para: string[] = [];
  let paraAt = 0;
  const flush = () => {
    if (para.length) blocks.push({ kind: "paragraph", inline: joined(para), from: paraAt + 1, to: paraAt + para.length });
    para = [];
  };
  let i = 0;
  while (i < lines.length) {
    const line = lines[i]!;
    let m: RegExpExecArray | null;
    if (!line.trim()) {
      flush();
      i++;
      continue;
    }
    if (!(m = FENCE.exec(line)) && !HEADING.test(line) && !RULE.test(line) && !QUOTE.test(line) && !ITEM.test(line) && !table(lines, i)) {
      if (!para.length) paraAt = i;
      para.push(line.trim());
      i++;
      continue;
    }
    flush();
    const at = i;
    if (m) {
      const code: string[] = [];
      while (++i < lines.length && !closes(lines[i]!, m[1]!)) code.push(lines[i]!);
      blocks.push({ kind: "code", lang: m[2] ?? "", text: code.join("\n"), from: at + 1, to: Math.min(i, lines.length - 1) + 1 });
      i++;
    } else if ((m = HEADING.exec(line))) {
      const inline = parseInline(m[2]!);
      blocks.push({ kind: "heading", level: m[1]!.length, id: idOf(plain(inline)), inline, from: at + 1, to: at + 1 });
      i++;
    } else if (RULE.test(line)) {
      blocks.push({ kind: "rule", from: at + 1, to: at + 1 });
      i++;
    } else if (QUOTE.test(line)) {
      const quoted: string[] = [];
      for (; i < lines.length && (m = QUOTE.exec(lines[i]!)); i++) quoted.push(m[1]!);
      blocks.push({ kind: "quote", inline: joined(quoted), from: at + 1, to: i });
    } else if (ITEM.test(line)) {
      const [list, next] = parseList(lines, i);
      blocks.push(list);
      i = next;
    } else {
      const head = cells(line);
      const rows: MdInline[][][] = [];
      for (i += 2; i < lines.length && lines[i]!.includes("|"); i++) rows.push(cells(lines[i]!));
      blocks.push({ kind: "table", head, rows, from: at + 1, to: i });
    }
  }
  flush();
  return blocks;
}

/** Line `i` starts a table: it has cells, and the line after it is a divider (`| --- | :-: |`). */
const table = (lines: string[], i: number) => lines[i]!.includes("|") && (lines[i + 1] ?? "").includes("|") && DIVIDER.test(lines[i + 1]!);

/** The outline of a text: its sections as two levels, each with the id of its heading. The lone heading at the top (the document's title)
 * is left out; the highest level left and the next one are kept, deeper ones are not; a heading of the next level with no section above
 * it is a section itself. Under 3 entries in all, there is no outline. */
export function markdownOutline(source: string): MdOutlineEntry[] {
  let heads = parseMarkdown(source).flatMap((b) => (b.kind === "heading" ? [b] : []));
  const highest = Math.min(...heads.map((h) => h.level));
  if (heads[0]?.level === highest && heads.filter((h) => h.level === highest).length === 1) heads = heads.slice(1);
  const top = Math.min(...heads.map((h) => h.level));
  const out: MdOutlineEntry[] = [];
  for (const h of heads) {
    if (h.level > top + 1) continue;
    const entry = { id: h.id, text: plain(h.inline), from: h.from, under: [] };
    if (h.level === top || !out.length) out.push(entry);
    else out[out.length - 1]!.under.push(entry);
  }
  return out.length + out.reduce((n, e) => n + e.under.length, 0) < 3 ? [] : out;
}

/** One unit of a text, as a page that comments it draws it, row by row: a block, or a list item drawn as a list of that item alone (its
 * number kept, `start`; a sub-item one level in, `depth` 1, its sub-items drawn as units of their own). `end`: the unit closes its list,
 * the space after the list goes after it. A list itself is not one. */
export interface MdUnit extends MdSpan { block: MdBlock; depth: number; end: boolean }

/** A text's blocks as units, in order: each block, each list item and sub-item. */
export function markdownUnits(blocks: readonly MdBlock[]): MdUnit[] {
  const one = (list: MdList, item: MdItem, j: number): MdList => ({ ...list, start: list.start + j, items: [{ ...item, sub: null }], from: item.from, to: item.to });
  return blocks.flatMap((b): MdUnit[] => {
    if (b.kind !== "list") return [{ from: b.from, to: b.to, block: b, depth: 0, end: false }];
    return b.items.flatMap((item, j) => {
      const last = j === b.items.length - 1;
      const subs = item.sub?.items ?? [];
      return [
        { from: item.from, to: item.to, block: one(b, item, j), depth: 0, end: last && !subs.length },
        ...subs.map((sub, k) => ({ from: sub.from, to: sub.to, block: one(item.sub!, sub, k), depth: 1, end: last && k === subs.length - 1 })),
      ];
    });
  });
}
