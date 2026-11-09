import { test } from "node:test";
import assert from "node:assert/strict";
import { parseInline, parseMarkdown } from "./markdown.ts";

const text = (t: string) => ({ kind: "text", text: t });

test("a paragraph keeps its line breaks, and a blank line starts another", () => {
  assert.deepEqual(parseMarkdown("un\ndeux\n\ntrois"), [
    { kind: "paragraph", inline: [text("un"), { kind: "br" }, text("deux")] },
    { kind: "paragraph", inline: [text("trois")] },
  ]);
});

test("headings keep their level, and a fenced block keeps its text as it is", () => {
  assert.deepEqual(parseMarkdown("## Diagnostic\n```sql\nSELECT * FROM t WHERE a < 2\n\n  ORDER BY id\n```"), [
    { kind: "heading", level: 2, inline: [text("Diagnostic")] },
    { kind: "code", lang: "sql", text: "SELECT * FROM t WHERE a < 2\n\n  ORDER BY id" },
  ]);
});

test("an unclosed fence runs to the end", () => {
  assert.deepEqual(parseMarkdown("```\na\nb"), [{ kind: "code", lang: "", text: "a\nb" }]);
});

test("a list is ordered from its first number or not, its indented items under the item before", () => {
  const [list] = parseMarkdown("3. un\n4. deux\n   - a\n   - b\n5. trois");
  assert.deepEqual(list, {
    kind: "list", ordered: true, start: 3, items: [
      { inline: [text("un")], sub: null },
      { inline: [text("deux")], sub: { kind: "list", ordered: false, start: 1, items: [{ inline: [text("a")], sub: null }, { inline: [text("b")], sub: null }] } },
      { inline: [text("trois")], sub: null },
    ],
  });
});

test("a list goes on over a blank line when an item follows, and an indented line continues its item", () => {
  const [list, after] = parseMarkdown("- un\n  suite\n\n- deux\n\nfin");
  assert.deepEqual(list, {
    kind: "list", ordered: false, start: 1,
    items: [{ inline: [text("un"), { kind: "br" }, text("suite")], sub: null }, { inline: [text("deux")], sub: null }],
  });
  assert.deepEqual(after, { kind: "paragraph", inline: [text("fin")] });
});

test("a table is a head and its rows, a quote its lines, a rule a rule", () => {
  assert.deepEqual(parseMarkdown("| a | b |\n| --- | :-: |\n| `x` | 2 |\n\n> dit\n> ainsi\n\n---"), [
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
