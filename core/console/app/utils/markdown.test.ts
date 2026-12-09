import { test } from "node:test";
import assert from "node:assert/strict";
import { markdownOutline, markdownUnits, parseInline, parseMarkdown, type MdBlock, type MdOutlineEntry } from "./markdown.ts";

/** The tree without its spans, which `the lines a block or an item takes` tests apart. */
const bare = <T,>(x: T): T => JSON.parse(JSON.stringify(x, (k, v) => (k === "from" || k === "to" ? undefined : v)));
const blocksOf = (source: string): MdBlock[] => bare(parseMarkdown(source));

const text = (t: string) => ({ kind: "text", text: t });

test("a paragraph keeps its line breaks, and a blank line starts another", () => {
  assert.deepEqual(blocksOf("un\ndeux\n\ntrois"), [
    { kind: "paragraph", inline: [text("un"), { kind: "br" }, text("deux")] },
    { kind: "paragraph", inline: [text("trois")] },
  ]);
});

test("headings keep their level, and a fenced block keeps its text as it is", () => {
  assert.deepEqual(blocksOf("## Diagnostic\n```sql\nSELECT * FROM t WHERE a < 2\n\n  ORDER BY id\n```"), [
    { kind: "heading", level: 2, id: "md-diagnostic", inline: [text("Diagnostic")] },
    { kind: "code", lang: "sql", text: "SELECT * FROM t WHERE a < 2\n\n  ORDER BY id" },
  ]);
});

test("an unclosed fence runs to the end", () => {
  assert.deepEqual(blocksOf("```\na\nb"), [{ kind: "code", lang: "", text: "a\nb" }]);
});

test("a list is ordered from its first number or not, its indented items under the item before", () => {
  const [list] = blocksOf("3. un\n4. deux\n   - a\n   - b\n5. trois");
  assert.deepEqual(list, {
    kind: "list", ordered: true, start: 3, items: [
      { inline: [text("un")], sub: null },
      { inline: [text("deux")], sub: { kind: "list", ordered: false, start: 1, items: [{ inline: [text("a")], sub: null }, { inline: [text("b")], sub: null }] } },
      { inline: [text("trois")], sub: null },
    ],
  });
});

test("a list goes on over a blank line when an item follows, and an indented line continues its item", () => {
  const [list, after] = blocksOf("- un\n  suite\n\n- deux\n\nfin");
  assert.deepEqual(list, {
    kind: "list", ordered: false, start: 1,
    items: [{ inline: [text("un"), { kind: "br" }, text("suite")], sub: null }, { inline: [text("deux")], sub: null }],
  });
  assert.deepEqual(after, { kind: "paragraph", inline: [text("fin")] });
});

test("a table is a head and its rows, a quote its lines, a rule a rule", () => {
  assert.deepEqual(blocksOf("| a | b |\n| --- | :-: |\n| `x` | 2 |\n\n> dit\n> ainsi\n\n---"), [
    { kind: "table", head: [[text("a")], [text("b")]], rows: [[[{ kind: "code", text: "x" }], [text("2")]]] },
    { kind: "quote", inline: [text("dit"), { kind: "br" }, text("ainsi")] },
    { kind: "rule" },
  ]);
});

test("code, strong and emphasis are read inline; an underscore inside a word is a letter", () => {
  assert.deepEqual(parseInline("**gras** et *penché* : `a_b` created_at _là_"), [
    { kind: "strong", children: [text("gras")] }, text(" et "), { kind: "em", children: [text("penché")] }, text(" : "),
    { kind: "code", text: "a_b" }, text(" created_at "), { kind: "em", children: [text("là")] },
  ]);
  assert.deepEqual(parseInline("2 * 3 * 4"), [text("2 * 3 * 4")]);
  assert.deepEqual(parseInline("\\*pas penché\\*"), [text("*pas penché*")]);
});

test("a link goes only to the web or a mail; a bare address is a link, without its closing punctuation", () => {
  assert.deepEqual(parseInline("[la PR](https://example.org/pr/1)"), [{ kind: "link", href: "https://example.org/pr/1", children: [text("la PR")] }]);
  assert.deepEqual(parseInline("[clic](javascript:alert(1))"), [text("clic")]);
  assert.deepEqual(parseInline("voir https://example.org/a."), [text("voir "), { kind: "link", href: "https://example.org/a", children: [text("https://example.org/a")] }, text(".")]);
});

const ids = (source: string) => blocksOf(source).flatMap((b) => (b.kind === "heading" ? [b.id] : []));
const leaves = (entries: MdOutlineEntry[]): MdOutlineEntry[] => entries.flatMap((e) => [e, ...leaves(e.under)]);
const linkOf = (source: string) => parseInline(source).find((n) => n.kind === "link");

test("a heading's id is md- and its slug: accents gone, marks off, code kept, a leading digit kept", () => {
  assert.deepEqual(ids("# Périmètre\n## **Gras** et `code`\n## 1. Contexte\n## Où : la page"), ["md-perimetre", "md-gras-et-code", "md-1-contexte", "md-ou-la-page"]);
});

test("a heading with no latin letter is md-section", () => {
  assert.deepEqual(ids("## ???\n## 日本"), ["md-section", "md-section-1"]);
});

test("twins get -1, -2, and a suffix already taken is skipped", () => {
  assert.deepEqual(ids("## Titre\n## Titre\n## Titre 1\n## Titre"), ["md-titre", "md-titre-1", "md-titre-1-1", "md-titre-2"]);
});

test("an internal link is written GitHub's way and leads to the id of its heading", () => {
  assert.equal((linkOf("[voir](#problème)") as { href: string }).href, "#md-probleme");
  assert.equal((linkOf("[voir](#1-contexte)") as { href: string }).href, "#md-1-contexte");
  assert.equal((linkOf("[voir](#où--la-pleine-page)") as { href: string }).href, "#md-ou-la-pleine-page");
  assert.equal((linkOf("[voir](#probl%C3%A8me)") as { href: string }).href, "#md-probleme");
});

test("an empty fragment and an unsafe scheme stay text", () => {
  assert.deepEqual(parseInline("[x](#)"), [text("x")]);
  assert.deepEqual(parseInline("[x](javascript:alert(1))"), [text("x")]);
});

const DOC = "# Cadrage\n## Problème\n## Solution **proposée**\n### Détail\n#### Trop profond\n## Périmètre\n### Détail";

test("the lone # at the top is the document's title, left out of the outline", () => {
  assert.deepEqual(markdownOutline(DOC).map((e) => e.text), ["Problème", "Solution proposée", "Périmètre"]);
});

test("several # are kept as the first level", () => {
  assert.deepEqual(markdownOutline("# A\n# B\n# C").map((e) => e.text), ["A", "B", "C"]);
});

test("## and ### nest, #### is left out, an orphan ### is a first-level entry", () => {
  const outline = markdownOutline("### Orphelin\n## A\n### a1\n#### deep\n## B");
  assert.deepEqual(outline.map((e) => [e.text, e.under.map((u) => u.text)]), [["Orphelin", []], ["A", ["a1"]], ["B", []]]);
  assert.equal(outline[1]!.under[0]!.id, "md-a1");
});

test("under 3 entries, whatever their level, there is no outline", () => {
  assert.deepEqual(markdownOutline("# T\n## A\n### a1"), []);
  assert.equal(leaves(markdownOutline("# T\n## A\n### a1\n## B")).length, 3);
});

test("every id of the outline is the id of a heading", () => {
  const all = new Set(ids(DOC));
  assert.ok(leaves(markdownOutline(DOC)).length >= 4);
  for (const e of leaves(markdownOutline(DOC))) assert.ok(all.has(e.id), e.id);
});

test("a heading block carries its id", () => {
  const [h] = blocksOf("## A") as Extract<MdBlock, { kind: "heading" }>[];
  assert.equal(h!.id, "md-a");
});

const spans = (source: string) => parseMarkdown(source).map((b) => [b.kind, b.from, b.to]);

test("each block takes the lines it is written on, numbered from 1", () => {
  assert.deepEqual(spans("# Titre\n\nUn\npara\ngraphe\n\n```js\nx\n\ny\n```\n> a\n> b\n\n| a | b |\n|---|---|\n| 1 | 2 |\n---"), [
    ["heading", 1, 1], ["paragraph", 3, 5], ["code", 7, 11], ["quote", 12, 13], ["table", 15, 17], ["rule", 18, 18],
  ]);
});

test("an unclosed fence takes the lines to the end", () => {
  assert.deepEqual(spans("a\n\n```\nb\nc"), [["paragraph", 1, 1], ["code", 3, 5]]);
});

test("a list has its span, each item its own lines (continuations too), a sub-item its own", () => {
  const [list] = parseMarkdown("- un\n  suite\n- deux\n  - a\n  - b\n\n- trois\n\nfin");
  assert.ok(list?.kind === "list");
  assert.deepEqual([list.from, list.to], [1, 7]);
  assert.deepEqual(list.items.map((i) => [i.from, i.to]), [[1, 2], [3, 3], [7, 7]]);
  assert.deepEqual(list.items[1]!.sub!.items.map((i) => [i.from, i.to]), [[4, 4], [5, 5]]);
  assert.deepEqual(parseMarkdown("- un\n\nfin").map((b) => [b.from, b.to]), [[1, 1], [3, 3]]);
});

test("a text made of the brick's lines puts its blocks on the same lines, whatever breaks the file had", () => {
  // the brick splits "un\u2028deux\n\n# Titre\x0csuite\r\n- a\r- b\x85fin" on \u2028, \x0c, \x85, a lone \r…; the console is handed those lines joined by \n alone
  const lines = ["un", "deux", "", "# Titre", "suite", "- a", "- b", "fin"];   // what the brick's splitlines makes of the file above
  assert.equal(lines.length, 8);
  assert.deepEqual(spans(lines.join("\n")), [["paragraph", 1, 2], ["heading", 4, 4], ["paragraph", 5, 5], ["list", 6, 7], ["paragraph", 8, 8]]);
});

test("a text's units are its blocks and each list item alone, numbered as in its list, a sub-item one level in, the last closing the list", () => {
  const units = markdownUnits(parseMarkdown("# T\n\n3. a\n4. b\n   - c\n\nFin"));
  assert.deepEqual(units.map((u) => [u.from, u.to, u.depth, u.end]), [[1, 1, 0, false], [3, 3, 0, false], [4, 4, 0, false], [5, 5, 1, true], [7, 7, 0, false]]);
  const b = units[2]!.block;
  assert.ok(b.kind === "list");
  assert.deepEqual([b.ordered, b.start, b.items.length, b.items[0]!.sub], [true, 4, 1, null]);
  const c = units[3]!.block;
  assert.ok(c.kind === "list");
  assert.deepEqual([c.ordered, c.start], [false, 1]);
});

const v1 = "# Plan\n\n- un\n  suite de un\n  - sous\n- deux\n\n1. Lancer :\n   ```bash\n   pnpm test\n\n   pnpm lint\n   ```\n2. Vérifier\n\nFin.";

test("329:C7 a fenced block inside an item stays in it, blank lines too, and the list goes on after it", () => {
  const units = markdownUnits(parseMarkdown(v1));
  assert.deepEqual(units.map((u) => [u.from, u.to]), [[1, 1], [3, 4], [5, 5], [6, 6], [8, 13], [14, 14], [16, 16]]);
  const run = units[4]!.block;
  assert.ok(run.kind === "list");
  assert.deepEqual(run.items[0]!.code, [{ lang: "bash", text: "pnpm test\n\npnpm lint" }]);
  const next = units[5]!.block;
  assert.ok(next.kind === "list");
  assert.deepEqual([next.ordered, next.start, next.items[0]!.code], [true, 2, undefined]);
  assert.equal(units[6]!.block.kind, "paragraph");
});

test("329:C7 a line that reads as an item inside a fence in an item stays code, and an unclosed fence runs to the end", () => {
  const [kept] = parseMarkdown("- a\n  ```\n  - x\n  ```\n- b");
  assert.ok(kept?.kind === "list");
  assert.deepEqual(kept.items.map((i) => [i.from, i.to]), [[1, 4], [5, 5]]);
  assert.deepEqual(kept.items[0]!.code, [{ lang: "", text: "- x" }]);
  const [open] = parseMarkdown("- a\n  ```\n  - x\n- y");
  assert.ok(open?.kind === "list");
  assert.deepEqual(open.items.map((i) => [i.from, i.to]), [[1, 4]]);
  assert.deepEqual(open.items[0]!.code, [{ lang: "", text: "- x\n- y" }]);
});

test("329:C9 a blank line between an item and its indented fence leaves the code in the item, and the list goes on", () => {
  const blocks = parseMarkdown("- step one\n\n  ```sh\n  make\n  ```\n- step two");
  assert.deepEqual(blocks.map((b) => b.kind), ["list"]);
  const [list] = blocks;
  assert.ok(list?.kind === "list");
  assert.deepEqual(list.items.map((i) => [i.from, i.to]), [[1, 5], [6, 6]]);
  assert.deepEqual(list.items[0]!.code, [{ lang: "sh", text: "make" }]);
});

test("329:C13 a line that only begins with the fence's marks does not close it: the close is the marks alone, as long as the opening", () => {
  const [list, after] = parseMarkdown("- a\n  ```\n  ```py\n  x\n  ```\n- b\n\n````\n```\n````\nFin");
  assert.ok(list?.kind === "list");
  assert.deepEqual(list.items.map((i) => [i.from, i.to]), [[1, 5], [6, 6]]);
  assert.deepEqual(list.items[0]!.code, [{ lang: "", text: "```py\nx" }]);
  assert.deepEqual([after?.kind, (after as { text?: string }).text], ["code", "```"]);
});

test("415:C10 an outline entry says the line of its heading", () => {
  const outline = markdownOutline("# T\n\n## A\ntext\n### a1\n## B\n");
  assert.deepEqual(outline.map((e) => [e.from, e.under.map((u) => u.from)]), [[3, [5]], [6, []]]);
});
